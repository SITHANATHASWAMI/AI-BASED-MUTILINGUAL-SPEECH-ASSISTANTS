"""Layout-preserving in-place PDF translator using PyMuPDF (MuPDF HarfBuzz + Noto TTFs).

Erases ONLY replaced text spans (`PDF_REDACT_LINE_ART_NONE` + `PDF_REDACT_IMAGE_NONE`),
so 100% of table borders, outer frames, logos, diagrams, shaded boxes, rotated labels
(e.g., PO1..PO11), dates, codes, and checkmarks (√) stay pixel-perfect untouched.
"""

from __future__ import annotations

import base64
import html as _html
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from modules.module1_voice_ai.backend.gemini_client import generate_text
from modules.module1_voice_ai.backend.translator import resolve_language_metadata, translate_text_detailed

FONTS_DIR = Path(__file__).resolve().parent / "fonts"

# Pure numbers, punctuation, ticks, slashes, dates, or short code labels stay untouched
_SKIP_RE = re.compile(
    r"^[\s\d\./\\\-:|,;()\[\]{}+=*#•–—_√✓✔☑☒&@%]+$"
    r"|^(?:CO|PO|PSO|LO|SO)\s*\d{1,2}(?:\s*\(\s*\d+\s*\))?$"
    r"|^[A-Z0-9]{2,5}\d{2,4}[A-Z]?$"
    r"|^\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4}$",
    re.IGNORECASE,
)

# Short single-token codes/symbols kept inside place when standing alone in a table cell
_CELL_CODE_LINE_RE = re.compile(r"^(?:[√✓✔/]+|(?:CO|PO|PSO)\s*\d+(?:\s*\(\s*\d+\s*\))?)$", re.IGNORECASE)


def _should_translate(text: str) -> bool:
    t = (text or "").strip()
    if not t or len(t) < 2:
        return False
    if _SKIP_RE.match(t) or _CELL_CODE_LINE_RE.match(t):
        return False
    # Must contain at least 2 letters (avoid translating "I", "/", "-", "2.", etc.)
    letters = sum(1 for ch in t if ch.isalpha())
    return letters >= 2


def _color_int_to_hex(color_int: int) -> str:
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    return f"#{r:02x}{g:02x}{b:02x}"


def _build_font_css(target_lang: str, sample_text: str = "") -> Tuple[str, List[str]]:
    """Return (@font-face CSS, font-family stack) bundling ONLY fonts actually needed."""
    short = (target_lang or "").split("-")[0].lower()
    script_files = [
        ("NotoSansTamil", "NotoSansTamil-Regular.ttf", "ta", lambda c: "\u0B80" <= c <= "\u0BFF"),
        ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf", "hi", lambda c: "\u0900" <= c <= "\u097F"),
        ("NotoSansTelugu", "NotoSansTelugu-Regular.ttf", "te", lambda c: "\u0C00" <= c <= "\u0C7F"),
        ("NotoSansKannada", "NotoSansKannada-Regular.ttf", "kn", lambda c: "\u0C80" <= c <= "\u0CFF"),
        ("NotoSansBengali", "NotoSansBengali-Regular.ttf", "bn", lambda c: "\u0980" <= c <= "\u09FF"),
    ]
    faces: List[str] = []
    families: List[str] = []

    latin = FONTS_DIR / "NotoSans-Regular.ttf"
    if latin.exists():
        faces.append('@font-face { font-family: "NotoSans"; src: url("NotoSans-Regular.ttf"); }')
        families.append('"NotoSans"')

    for fam, fname, code, pred in script_files:
        if (FONTS_DIR / fname).exists() and (code == short or (sample_text and any(pred(ch) for ch in sample_text))):
            faces.append(f'@font-face {{ font-family: "{fam}"; src: url("{fname}"); }}')
            families.append(f'"{fam}"')

    families.append("sans-serif")
    return "\n".join(faces), families


def _batch_translate_items(
    items: List[Dict[str, Any]],
    target_lang: str,
    source_lang: str = "auto",
) -> Tuple[Dict[str, str], str]:
    """Translate all extracted blocks with 1-to-1 ID preservation via Gemini JSON."""
    meta = resolve_language_metadata(target_lang)
    target_name = meta["name"]
    code = meta["code"]
    result_map: Dict[str, str] = {}
    engine_used = "fallback"

    # Process in chunks of 45 items for fast, reliable JSON responses
    batch_size = 45
    for start in range(0, len(items), batch_size):
        chunk = items[start : start + batch_size]
        payload = {str(it["id"]): it["text"] for it in chunk}
        prompt = (
            f"You are a professional academic and technical document translator.\n"
            f"Translate every string value in the JSON object below into accurate, natural {target_name} ({code}).\n"
            f"Rules:\n"
            f"- Return ONLY a valid JSON object with the exact same numeric string keys.\n"
            f"- Do NOT omit, merge, skip, or summarize any key.\n"
            f"- Fix missing spaces when obvious (e.g. 'VELAMMALENGINEERINGCOLLEGE' -> proper words).\n"
            f"- Keep exact codes, course IDs, acronyms, dates, numbers, and checkmarks unchanged "
            f"(e.g., 23CS301T, CO1, CO3, CO4, PO1, PSO1, SDD, ODD, 28.9.2026, (10), (25), (50), √).\n\n"
            f"{json.dumps(payload, ensure_ascii=False)}"
        )
        raw = generate_text(prompt, timeout=35.0)
        parsed: Optional[Dict[str, Any]] = None
        if raw:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
                cleaned = re.sub(r"\s*```$", "", cleaned)
            try:
                cand = json.loads(cleaned)
                if isinstance(cand, dict):
                    parsed = cand
            except Exception:
                # Extract first {...} JSON object if wrapped in prose
                m = re.search(r"\{[\s\S]*\}", cleaned)
                if m:
                    try:
                        cand = json.loads(m.group(0))
                        if isinstance(cand, dict):
                            parsed = cand
                    except Exception:
                        parsed = None

        if parsed is not None:
            engine_used = "gemini:layout-json"
            for it in chunk:
                k = str(it["id"])
                val = parsed.get(k)
                if isinstance(val, str) and val.strip():
                    result_map[k] = val.strip()
                else:
                    # Single-item fallback if Gemini missed a key
                    single = translate_text_detailed(it["text"], target_locale=target_lang, source_locale=source_lang)
                    result_map[k] = single.get("translated_text") or it["text"]
        else:
            # Whole-batch fallback via translate_text_detailed
            for it in chunk:
                k = str(it["id"])
                single = translate_text_detailed(it["text"], target_locale=target_lang, source_locale=source_lang)
                result_map[k] = single.get("translated_text") or it["text"]
                if single.get("engine_used"):
                    engine_used = single["engine_used"]

    return result_map, engine_used


def _extract_translatable_blocks(page: Any) -> List[Dict[str, Any]]:
    """Extract horizontal text blocks/lines keeping exact bboxes and skipping pure codes/ticks."""
    blocks_out: List[Dict[str, Any]] = []
    data = page.get_text("dict")
    page_w = page.rect.width

    for block in data.get("blocks", []):
        if block.get("type") != 0:  # Skip image blocks — images/logos/diagrams stay untouched!
            continue
        lines = block.get("lines", [])
        if not lines:
            continue

        # Check line orientation — skip vertical/rotated headers (e.g. rotated PO1..PO11)
        horiz_lines = []
        for ln in lines:
            dx, dy = ln.get("dir", (1.0, 0.0))
            if abs(dx - 1.0) > 0.15 or abs(dy) > 0.15:
                continue
            spans = [sp for sp in ln.get("spans", []) if sp.get("text", "")]
            if not spans:
                continue
            line_text = "".join(sp["text"] for sp in spans).strip()
            if not _should_translate(line_text):
                continue
            horiz_lines.append((ln, spans, line_text))

        if not horiz_lines:
            continue

        # Decide whether to group all horizontal lines in this block as one coherent paragraph
        # (better grammar for multi-line descriptions like CO3/CO4) OR keep per-line when rows
        # are widely spaced or look like separate table cells.
        # Heuristic: group if vertical gap <= 1.6 * font_size AND left edges align within 18pt.
        groups: List[List[Tuple[Any, Any, str]]] = []
        for entry in horiz_lines:
            ln, spans, _ = entry
            if not groups:
                groups.append([entry])
                continue
            prev_ln, prev_spans, _ = groups[-1][-1]
            prev_bbox = prev_ln["bbox"]
            cur_bbox = ln["bbox"]
            avg_fs = max(7.0, float(prev_spans[0].get("size", 10.0)))
            v_gap = cur_bbox[1] - prev_bbox[3]
            x_diff = abs(cur_bbox[0] - prev_bbox[0])
            # Also split if the previous line is separated horizontally (two columns)
            same_col = x_diff <= 22.0 or (cur_bbox[0] >= prev_bbox[0] - 8 and cur_bbox[2] <= prev_bbox[2] + 35)
            # Don't merge short header lines with different font sizes
            prev_fs = float(prev_spans[0].get("size", 10.0))
            cur_fs = float(spans[0].get("size", 10.0))
            same_size = abs(prev_fs - cur_fs) <= 1.5
            # Don't merge lines separated horizontally on the same y row (table columns)
            same_row = abs(cur_bbox[1] - prev_bbox[1]) < avg_fs * 0.5
            if (not same_row) and same_col and same_size and (-2.0 <= v_gap <= avg_fs * 1.15):
                groups[-1].append(entry)
            else:
                groups.append([entry])

        for grp in groups:
            x0 = min(e[0]["bbox"][0] for e in grp)
            y0 = min(e[0]["bbox"][1] for e in grp)
            x1 = max(e[0]["bbox"][2] for e in grp)
            y1 = max(e[0]["bbox"][3] for e in grp)
            text = re.sub(r"\s+", " ", " ".join(e[2] for e in grp)).strip()
            if not _should_translate(text):
                continue

            first_span = grp[0][1][0]
            fs = float(first_span.get("size", 10.0))
            flags = int(first_span.get("flags", 0))
            is_bold = bool(flags & 16) or "bold" in str(first_span.get("font", "")).lower()
            color_hex = _color_int_to_hex(int(first_span.get("color", 0)))

            # Simple centered detection for headings near top/center
            cx = (x0 + x1) / 2.0
            is_centered = (abs(cx - page_w / 2.0) < 32.0) and (x0 > 60) and (page_w - x1 > 60)

            blocks_out.append({
                "bbox": (x0, y0, x1, y1),
                "text": text,
                "font_size": fs,
                "bold": is_bold,
                "color": color_hex,
                "align": "center" if is_centered else "left",
                "num_lines": len(grp),
            })

    return blocks_out


def translate_pdf_in_place(
    *,
    source_pdf_path: Path,
    output_pdf_path: Path,
    target_lang: str,
    source_lang: str = "auto",
    max_pages: int = 20,
) -> Optional[Dict[str, Any]]:
    """Translate a native PDF in place, preserving ALL table lines, borders, logos, diagrams & ticks.

    Returns dict with {translated_text, engine_used, font_used, size_bytes, unicode_pdf,
    harfbuzz_shaped, layout_preserved, blocks_translated, data_base64} or None if the PDF
    has no native text (scanned PDF -> fall back to OCR pipeline).
    """
    try:
        import pymupdf as fitz  # PyMuPDF (>=1.24, zero deprecation warning)
    except ImportError:
        try:
            import fitz  # noqa: F401
        except ImportError:
            return None

    if not source_pdf_path.exists():
        return None

    doc = fitz.open(str(source_pdf_path))
    if len(doc) == 0:
        doc.close()
        return None

    pages_to_process = min(len(doc), max_pages)
    all_items: List[Dict[str, Any]] = []
    per_page_items: List[List[Dict[str, Any]]] = []
    next_id = 0

    for pno in range(pages_to_process):
        page_blocks = _extract_translatable_blocks(doc[pno])
        for b in page_blocks:
            b["id"] = next_id
            next_id += 1
            all_items.append(b)
        per_page_items.append(page_blocks)

    if not all_items:
        doc.close()
        return None  # Scanned PDF — caller should use OCR + fpdf2 pipeline

    translations_map, engine_used = _batch_translate_items(all_items, target_lang, source_lang)
    combined_sample = " ".join(translations_map.values())

    font_face_css, fam_list = _build_font_css(target_lang, combined_sample)
    font_family_css = ", ".join(fam_list)
    archive = fitz.Archive(str(FONTS_DIR)) if FONTS_DIR.exists() else None

    full_translated_lines: List[str] = []

    for pno in range(pages_to_process):
        page = doc[pno]
        items = per_page_items[pno]
        if not items:
            continue

        # Build redaction rects ONLY around text spans that we actually replace.
        # Pass fill=False (no opaque white box) + NONE for line-art & images so EVERY
        # table border, outer frame, logo, diagram, and shaded cell remains 100% intact!
        for it in items:
            r = fitz.Rect(it["bbox"])
            # Slightly inset vertically so horizontal cell borders are never clipped
            redact_r = fitz.Rect(r.x0 + 0.3, r.y0 + 0.3, r.x1 - 0.3, r.y1 - 0.3)
            page.add_redact_annot(redact_r, fill=False)

        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_NONE,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
        )

        # Insert translated HarfBuzz-shaped HTML text into each exact original bbox
        for it in items:
            t_text = translations_map.get(str(it["id"]), it["text"])
            full_translated_lines.append(t_text)

            x0, y0, x1, y1 = it["bbox"]

            # Give centered titles gentle horizontal room so short headers stay on 1 line
            pad_l = 0.0
            pad_r = 2.0
            pad_b = max(2.5, it["font_size"] * 0.45) if it["num_lines"] == 1 else 2.0
            if it["align"] == "center" and it["num_lines"] == 1:
                pad_l = 24.0
                pad_r = 24.0

            # Clamp strictly against nearest neighbors on the same row to prevent touching
            for other in items:
                if other["id"] == it["id"]:
                    continue
                ox0, oy0, ox1, oy1 = other["bbox"]
                if min(y1, oy1) - max(y0, oy0) > 1.0:
                    if ox0 >= x1 - 2.0:
                        pad_r = min(pad_r, max(0.0, ox0 - x1 - 4.0))
                    if ox1 <= x0 + 2.0:
                        pad_l = min(pad_l, max(0.0, x0 - ox1 - 4.0))

            # Slightly shrink base font size for Indic scripts so cell lines stay clean
            short = (target_lang or "").split("-")[0].lower()
            is_indic = short in {"ta", "hi", "te", "kn", "bn", "ml", "mr"}
            target_fs = max(6.0, it["font_size"] * (0.74 if is_indic else 0.90))

            # Allow multi-line paragraphs to expand gently without touching the next block
            extra_h = 0.0
            if it["num_lines"] >= 2:
                next_y = page.rect.height - 20.0
                for other in items:
                    if other["id"] == it["id"]:
                        continue
                    ox0, oy0, ox1, oy1 = other["bbox"]
                    if oy0 >= y1 - 2.0 and min(x1, ox1) - max(x0, ox0) > 4.0:
                        next_y = min(next_y, oy0 - 2.0)
                extra_h = max(0.0, min(14.0, next_y - y1))

            dest_rect = fitz.Rect(
                max(2.0, x0 - pad_l),
                max(2.0, y0 - 0.5),
                min(page.rect.width - 2.0, x1 + pad_r),
                min(page.rect.height - 2.0, y1 + pad_b + extra_h),
            )

            weight = "bold" if it["bold"] else "normal"
            escaped = _html.escape(t_text)
            css = (
                f"{font_face_css}\n"
                f"body {{ margin: 0; padding: 0; font-family: {font_family_css}; "
                f"font-size: {target_fs:.1f}pt; font-weight: {weight}; "
                f"line-height: 1.2; color: {it['color']}; text-align: {it['align']}; }}"
            )
            try:
                page.insert_htmlbox(
                    dest_rect,
                    f"<div>{escaped}</div>",
                    css=css,
                    archive=archive,
                    scale_low=0.35,
                )
            except Exception as ie:
                print(f"insert_htmlbox warning block {it['id']}: {ie}")

    try:
        doc.subset_fonts()
    except Exception as se:
        print(f"subset_fonts warning: {se}")

    doc.save(str(output_pdf_path), garbage=4, deflate=True, clean=True)
    doc.close()

    size_bytes = output_pdf_path.stat().st_size
    data_b64 = base64.b64encode(output_pdf_path.read_bytes()).decode("ascii") if size_bytes <= 2_600_000 else None

    return {
        "format": "pdf",
        "filename": output_pdf_path.name,
        "path": str(output_pdf_path),
        "size_bytes": size_bytes,
        "font_used": f"PyMuPDF HarfBuzz ({', '.join(f.strip(chr(34)) for f in fam_list[:2])})",
        "unicode_pdf": True,
        "harfbuzz_shaped": True,
        "layout_preserved": True,
        "blocks_translated": len(all_items),
        "translated_text": "\n".join(full_translated_lines),
        "engine_used": engine_used,
        "mime_type": "application/pdf",
        "data_base64": data_b64,
        "url": "",  # Filled by caller
    }
