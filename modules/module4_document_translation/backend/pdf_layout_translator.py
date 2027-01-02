"""Layout-preserving in-place PDF translator using PyMuPDF (MuPDF HarfBuzz + Noto TTFs).

Preserves exact original document format:
- Erases ONLY replaced text spans (`PDF_REDACT_LINE_ART_NONE` + `PDF_REDACT_IMAGE_NONE`),
  keeping 100% of table borders, outer frames, logos, diagrams, shaded boxes, rotated
  headers (PO1..PO11, PSO1..PSO2), and checkmarks (√) pixel-perfect untouched.
- Extracts real enclosing table cell rectangles from `page.get_drawings()` so labels stay
  centered/left/right-aligned inside their true cell boundaries with zero border overlap
  or awkward wrapping.
- Locks immutable tokens (dates, course codes, CO/PO/PSO codes, parenthesized marks like
  `(10)`, `(20)`, `(25)`, `(50)`) via `[[N]]` placeholders so the LLM NEVER drops, alters,
  or hallucinates duplicate numbers/marks.
- Preserves Regular vs Bold weights using bundled Noto Sans Regular/Bold TTFs and subsets
  embedded fonts so output PDFs stay tiny (~50–90 KB).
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

_CELL_CODE_LINE_RE = re.compile(r"^(?:[√✓✔/]+|(?:CO|PO|PSO)\s*\d+(?:\s*\(\s*\d+\s*\))?)$", re.IGNORECASE)

# Immutable tokens masked before LLM translation so marks, codes, dates & numbers NEVER drift
_IMMUTABLE_TOKEN_RE = re.compile(
    r"\b\d{1,2}[./\-]\d{1,2}[./\-]\d{2,4}\b"                  # Dates: 28.9.2026
    r"|\b\d{4}\s*[-–—]\s*\d{4}\b"                             # Year ranges: 2026 - 2027
    r"|\b(?:CO|PO|PSO|LO|SO)\s*\d{1,2}(?:\s*\(\s*\d+\s*\))?"  # CO3, CO3(25), PO1, PSO2
    r"|\b\d{2}[A-Z]{2,4}\d{3}[A-Z]?\b"                        # Course codes: 23CS301T
    r"|\(\s*\d+(?:\.\d+)?\s*\)"                               # Marks in parens: (10), (20), (50)
    r"|(?<=\s)[IVX]{1,4}\b(?=$|\s)"                           # Roman numerals: - II, - III
    r"|[√✓✔]"                                                  # Checkmarks
)

# Check duplicate parenthesized numbers hallucinated by LLMs, e.g. "(10) (20)" when orig only had "(20)"
_PAREN_NUM_RE = re.compile(r"\(\s*\d+(?:\.\d+)?\s*\)")


def _should_translate(text: str) -> bool:
    t = (text or "").strip()
    if not t or len(t) < 2:
        return False
    if _SKIP_RE.match(t) or _CELL_CODE_LINE_RE.match(t):
        return False
    letters = sum(1 for ch in t if ch.isalpha())
    return letters >= 2


def _mask_immutable(text: str) -> Tuple[str, Dict[str, str]]:
    """Replace dates, codes, marks & checkmarks with [[0]], [[1]] tokens before translation."""
    mapping: Dict[str, str] = {}

    def _repl(match: re.Match) -> str:
        tok = f"[[{len(mapping)}]]"
        mapping[tok] = match.group(0)
        return tok

    masked = _IMMUTABLE_TOKEN_RE.sub(_repl, text)
    return masked, mapping


def _unmask_and_verify(orig_text: str, translated: str, mapping: Dict[str, str]) -> str:
    """Restore masked tokens exactly once and strip any stray hallucinated parenthesized numbers."""
    out = translated
    for tok, orig_val in mapping.items():
        if tok in out:
            out = out.replace(tok, orig_val, 1)
            # Strip any accidental duplicate placeholder emitted by LLM
            out = out.replace(tok, "")
        else:
            # If the LLM dropped a locked token (rare), re-append only if value isn't already present
            if orig_val not in out:
                out = f"{out.rstrip()} {orig_val}"

    # Verify parenthesized marks (e.g. (10), (20), (50)) match the original multiset exactly
    orig_parens = _PAREN_NUM_RE.findall(orig_text)
    if orig_parens:
        allowed = list(orig_parens)

        def _keep_allowed(m: re.Match) -> str:
            val = m.group(0)
            norm = re.sub(r"\s+", "", val)
            for idx, a in enumerate(allowed):
                if re.sub(r"\s+", "", a) == norm:
                    allowed.pop(idx)
                    return val
            return ""  # Drop hallucinated duplicate/wrong mark

        out = _PAREN_NUM_RE.sub(_keep_allowed, out)

    out = re.sub(r"[ \t]{2,}", " ", out).strip()
    return out


def _color_int_to_hex(color_int: int) -> str:
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    return f"#{r:02x}{g:02x}{b:02x}"


def _build_font_css(target_lang: str, sample_text: str = "") -> Tuple[str, List[str]]:
    """Return (@font-face CSS, font-family stack) bundling ONLY Regular+Bold fonts actually needed."""
    short = (target_lang or "").split("-")[0].lower()
    script_files = [
        ("NotoSansTamil", "NotoSansTamil-Regular.ttf", "NotoSansTamil-Bold.ttf", "ta", lambda c: "\u0B80" <= c <= "\u0BFF"),
        ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf", "NotoSansDevanagari-Bold.ttf", "hi", lambda c: "\u0900" <= c <= "\u097F"),
        ("NotoSansTelugu", "NotoSansTelugu-Regular.ttf", None, "te", lambda c: "\u0C00" <= c <= "\u0C7F"),
        ("NotoSansKannada", "NotoSansKannada-Regular.ttf", None, "kn", lambda c: "\u0C80" <= c <= "\u0CFF"),
        ("NotoSansBengali", "NotoSansBengali-Regular.ttf", None, "bn", lambda c: "\u0980" <= c <= "\u09FF"),
    ]
    faces: List[str] = []
    families: List[str] = []

    latin = FONTS_DIR / "NotoSans-Regular.ttf"
    if latin.exists():
        faces.append('@font-face { font-family: "NotoSans"; font-weight: 400; src: url("NotoSans-Regular.ttf"); }')
        latin_bold = FONTS_DIR / "NotoSans-Bold.ttf"
        if latin_bold.exists():
            faces.append('@font-face { font-family: "NotoSans"; font-weight: 700; src: url("NotoSans-Bold.ttf"); }')
        families.append('"NotoSans"')

    for fam, reg_f, bold_f, code, pred in script_files:
        if (FONTS_DIR / reg_f).exists() and (code == short or (sample_text and any(pred(ch) for ch in sample_text))):
            faces.append(f'@font-face {{ font-family: "{fam}"; font-weight: 400; src: url("{reg_f}"); }}')
            if bold_f and (FONTS_DIR / bold_f).exists():
                faces.append(f'@font-face {{ font-family: "{fam}"; font-weight: 700; src: url("{bold_f}"); }}')
            families.append(f'"{fam}"')

    families.append("sans-serif")
    return "\n".join(faces), families


def _extract_grid_lines(page: Any) -> Tuple[List[Tuple[float, float, float]], List[Tuple[float, float, float]]]:
    """Extract vertical (x, y0, y1) and horizontal (y, x0, x1) table/border lines from page drawings."""
    v_lines: List[Tuple[float, float, float]] = []
    h_lines: List[Tuple[float, float, float]] = []
    for d in page.get_drawings():
        for item in d.get("items", []):
            kind = item[0]
            if kind == "l":
                p1, p2 = item[1], item[2]
                if abs(p1.x - p2.x) < 1.5 and abs(p1.y - p2.y) > 8:
                    v_lines.append((p1.x, min(p1.y, p2.y), max(p1.y, p2.y)))
                elif abs(p1.y - p2.y) < 1.5 and abs(p1.x - p2.x) > 8:
                    h_lines.append((p1.y, min(p1.x, p2.x), max(p1.x, p2.x)))
            elif kind == "re":
                r = item[1]
                if r.width > 8 and r.height > 8:
                    v_lines.append((r.x0, r.y0, r.y1))
                    v_lines.append((r.x1, r.y0, r.y1))
                    h_lines.append((r.y0, r.x0, r.x1))
                    h_lines.append((r.y1, r.x0, r.x1))
    return v_lines, h_lines


def _find_enclosing_cell(
    bbox: Tuple[float, float, float, float],
    v_lines: List[Tuple[float, float, float]],
    h_lines: List[Tuple[float, float, float]],
    page_w: float,
    page_h: float,
) -> Tuple[float, float, float, float]:
    """Return tightest enclosing table cell (cx0, cy0, cx1, cy1) around a text block."""
    x0, y0, x1, y1 = bbox
    ym = (y0 + y1) / 2.0
    xm = (x0 + x1) / 2.0

    cx0, cx1 = 12.0, page_w - 12.0
    cy0, cy1 = 12.0, page_h - 12.0

    for vx, vy0, vy1 in v_lines:
        if vy0 - 2.0 <= ym <= vy1 + 2.0:
            if vx <= x0 + 2.5 and vx > cx0:
                cx0 = vx
            if vx >= x1 - 2.5 and vx < cx1:
                cx1 = vx

    for hy, hx0, hx1 in h_lines:
        if hx0 - 2.0 <= xm <= hx1 + 2.0:
            if hy <= y0 + 2.5 and hy > cy0:
                cy0 = hy
            if hy >= y1 - 2.5 and hy < cy1:
                cy1 = hy

    return (cx0, cy0, cx1, cy1)


def _detect_alignment(
    bbox: Tuple[float, float, float, float],
    cell: Tuple[float, float, float, float],
    page_w: float,
) -> str:
    """Detect original left/center/right alignment accurately inside enclosing cell."""
    x0, _, x1, _ = bbox
    cx0, _, cx1, _ = cell
    cell_w = cx1 - cx0
    text_w = x1 - x0
    if cell_w <= 0 or text_w >= cell_w * 0.88:
        return "left"

    left_gap = x0 - cx0
    right_gap = cx1 - x1
    # Full-page header region centered check
    if cell_w > page_w * 0.72:
        if abs((x0 + x1) / 2.0 - page_w / 2.0) < 30.0 and left_gap > 55 and right_gap > 55:
            return "center"
        if right_gap < 60 and left_gap > page_w * 0.45:
            return "right"
        return "left"

    # Inside table cell: centered only when left and right whitespace both clearly exceed left padding
    if left_gap >= 12.0 and right_gap >= 12.0 and abs(left_gap - right_gap) <= max(12.0, cell_w * 0.20):
        return "center"
    if right_gap < 14.0 and left_gap > right_gap * 2.5 and left_gap > 25.0:
        return "right"
    return "left"


def _batch_translate_items(
    items: List[Dict[str, Any]],
    target_lang: str,
    source_lang: str = "auto",
) -> Tuple[Dict[str, str], str]:
    """Translate all extracted blocks with 1-to-1 ID + immutable-token locking via Gemini JSON."""
    meta = resolve_language_metadata(target_lang)
    target_name = meta["name"]
    code = meta["code"]
    result_map: Dict[str, str] = {}
    engine_used = "fallback"

    batch_size = 45
    for start in range(0, len(items), batch_size):
        chunk = items[start : start + batch_size]
        payload: Dict[str, str] = {}
        masks: Dict[str, Dict[str, str]] = {}
        for it in chunk:
            k = str(it["id"])
            masked, m_map = _mask_immutable(it["text"])
            payload[k] = masked
            masks[k] = m_map

        prompt = (
            f"You are a precision academic & official-form document translator.\n"
            f"Translate every string value in the JSON object below into accurate, natural {target_name} ({code}).\n"
            f"STRICT RULES:\n"
            f"1. Return ONLY a valid JSON object with the exact same numeric string keys.\n"
            f"2. Do NOT omit, merge, add, or reorder any key or line.\n"
            f"3. Every placeholder token like [[0]], [[1]], [[2]] MUST appear VERBATIM exactly once in its translated value — never drop, change, or duplicate any number or code.\n"
            f"4. Fix missing spaces in source words when obvious (e.g., 'VELAMMALENGINEERINGCOLLEGE' -> proper name in {target_name}).\n"
            f"5. Keep concise table labels concise so they fit the exact same table cell.\n\n"
            f"{json.dumps(payload, ensure_ascii=False)}"
        )
        try:
            raw = generate_text(prompt, timeout=35.0)
        except Exception as ge:
            print(f"Layout batch Gemini warning: {ge}")
            raw = None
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
                m = re.search(r"\{[\s\S]*\}", cleaned)
                if m:
                    try:
                        cand = json.loads(m.group(0))
                        if isinstance(cand, dict):
                            parsed = cand
                    except Exception:
                        parsed = None

        if parsed is not None:
            engine_used = "gemini:layout-locked-json"
            for it in chunk:
                k = str(it["id"])
                val = parsed.get(k)
                if isinstance(val, str) and val.strip():
                    result_map[k] = _unmask_and_verify(it["text"], val.strip(), masks[k])
                else:
                    single = translate_text_detailed(payload[k], target_locale=target_lang, source_locale=source_lang)
                    raw_s = single.get("translated_text") or payload[k]
                    result_map[k] = _unmask_and_verify(it["text"], raw_s, masks[k])
        else:
            for it in chunk:
                k = str(it["id"])
                single = translate_text_detailed(payload[k], target_locale=target_lang, source_locale=source_lang)
                raw_s = single.get("translated_text") or payload[k]
                result_map[k] = _unmask_and_verify(it["text"], raw_s, masks[k])
                if single.get("engine_used"):
                    engine_used = single["engine_used"]

    return result_map, engine_used


def _extract_translatable_blocks(page: Any) -> Tuple[List[Dict[str, Any]], List[Tuple[float, float, float]], List[Tuple[float, float, float]]]:
    """Extract horizontal text blocks/lines with exact bboxes, real table cell bounds, and alignment."""
    v_lines, h_lines = _extract_grid_lines(page)
    blocks_out: List[Dict[str, Any]] = []
    data = page.get_text("dict")
    page_w = page.rect.width
    page_h = page.rect.height

    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        lines = block.get("lines", [])
        if not lines:
            continue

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
            same_col = x_diff <= 22.0 or (cur_bbox[0] >= prev_bbox[0] - 8 and cur_bbox[2] <= prev_bbox[2] + 35)
            prev_fs = float(prev_spans[0].get("size", 10.0))
            cur_fs = float(spans[0].get("size", 10.0))
            same_size = abs(prev_fs - cur_fs) <= 1.5
            same_row = abs(cur_bbox[1] - prev_bbox[1]) < avg_fs * 0.5
            # Don't merge across horizontal table borders!
            crosses_hline = any(
                (prev_bbox[3] - 2.0 <= hy <= cur_bbox[1] + 2.0)
                and (hx0 <= (prev_bbox[0] + prev_bbox[2]) / 2.0 <= hx1)
                for hy, hx0, hx1 in h_lines
            )
            if (not same_row) and (not crosses_hline) and same_col and same_size and (-2.0 <= v_gap <= avg_fs * 1.15):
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

            bbox = (x0, y0, x1, y1)
            cell = _find_enclosing_cell(bbox, v_lines, h_lines, page_w, page_h)
            align = _detect_alignment(bbox, cell, page_w)

            blocks_out.append({
                "bbox": bbox,
                "cell": cell,
                "text": text,
                "font_size": fs,
                "bold": is_bold,
                "color": color_hex,
                "align": align,
                "num_lines": len(grp),
            })

    return blocks_out, v_lines, h_lines


def translate_pdf_in_place(
    *,
    source_pdf_path: Path,
    output_pdf_path: Path,
    target_lang: str,
    source_lang: str = "auto",
    max_pages: int = 20,
) -> Optional[Dict[str, Any]]:
    """Translate a native PDF in place, preserving exact format, borders, logos, diagrams & numbers."""
    try:
        import pymupdf as fitz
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
        page_blocks, _, _ = _extract_translatable_blocks(doc[pno])
        for b in page_blocks:
            b["id"] = next_id
            next_id += 1
            all_items.append(b)
        per_page_items.append(page_blocks)

    if not all_items:
        doc.close()
        return None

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

        # Also inspect untouched static text spans (dates/ticks/codes) so translated text never overlaps them
        all_static_rects: List[Tuple[float, float, float, float]] = []
        raw_dict = page.get_text("dict")
        replaced_rects = [fitz.Rect(it["bbox"]) for it in items]
        for blk in raw_dict.get("blocks", []):
            if blk.get("type") != 0:
                continue
            for ln in blk.get("lines", []):
                lr = fitz.Rect(ln["bbox"])
                if not any(lr.intersects(rr) for rr in replaced_rects):
                    all_static_rects.append((lr.x0, lr.y0, lr.x1, lr.y1))

        # Erase ONLY replaced text (keep 100% of table lines, borders, logos, diagrams & ticks!)
        for it in items:
            r = fitz.Rect(it["bbox"])
            redact_r = fitz.Rect(r.x0 + 0.3, r.y0 + 0.3, r.x1 - 0.3, r.y1 - 0.3)
            page.add_redact_annot(redact_r, fill=False)

        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_NONE,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
        )

        # Render translated text strictly inside its real enclosing table cell without touching neighbors
        short = (target_lang or "").split("-")[0].lower()
        is_indic = short in {"ta", "hi", "te", "kn", "bn", "ml", "mr"}

        for it in items:
            t_text = translations_map.get(str(it["id"]), it["text"])
            full_translated_lines.append(t_text)

            x0, y0, x1, y1 = it["bbox"]
            cx0, cy0, cx1, cy1 = it["cell"]
            pad_x = 3.0
            pad_y = 1.5

            # Start from real cell bounds (so short centered/left labels fit on 1 line inside their cell!)
            if it["align"] == "center":
                dest_x0 = max(cx0 + pad_x, min(x0 - 20.0, cx0 + pad_x))
                dest_x1 = min(cx1 - pad_x, max(x1 + 20.0, cx1 - pad_x))
            elif it["align"] == "right":
                dest_x0 = max(cx0 + pad_x, x0 - 40.0)
                dest_x1 = min(cx1 - pad_x, x1 + 4.0)
            else:
                dest_x0 = max(cx0 + pad_x, x0)
                dest_x1 = min(cx1 - pad_x, cx1 - pad_x)

            # Keep exact original vertical baseline (aligns labels straight with Sl.No. 1..8)
            dest_y0 = max(cy0 + pad_y, y0)
            dest_y1 = min(cy1 - pad_y, y1 + (max(2.5, it["font_size"] * 0.42) if it["num_lines"] == 1 else 14.0))

            # Strictly clamp against BOTH other translated blocks AND untouched static items (dates/ticks/codes)
            all_obstacles = [o["bbox"] for o in items if o["id"] != it["id"]] + all_static_rects
            for ox0, oy0, ox1, oy1 in all_obstacles:
                # Treat near-same-baseline pairs (e.g. logo caption vs academic year) as horizontal neighbors
                v_overlap = (min(y1 + 3.0, oy1) - max(y0 - 3.0, oy0) > 0.5) or (abs(oy0 - y0) <= 6.0)
                if v_overlap:
                    if ox0 >= x1 - 4.0 and ox0 >= x0 + 6.0:
                        dest_x1 = min(dest_x1, ox0 - 4.0)
                    if ox1 <= x0 + 4.0 and ox1 <= x1 - 6.0:
                        dest_x0 = max(dest_x0, ox1 + 4.0)
                h_overlap = min(dest_x1, ox1) - max(dest_x0, ox0) > 2.0
                if h_overlap and oy0 >= y1 - 1.5:
                    dest_y1 = min(dest_y1, oy0 - 1.5)

            # Guarantee positive usable rect
            if dest_x1 - dest_x0 < max(16.0, x1 - x0):
                dest_x0 = max(cx0 + 1.5, x0)
                dest_x1 = min(cx1 - 1.5, max(x1 + 2.0, dest_x0 + 18.0))
            if dest_y1 - dest_y0 < (y1 - y0):
                dest_y1 = min(cy1 - 1.0, y1 + 2.0)

            dest_rect = fitz.Rect(dest_x0, dest_y0, dest_x1, dest_y1)
            target_fs = max(5.8, it["font_size"] * (0.76 if is_indic else 0.90))
            weight = "700" if it["bold"] else "400"
            nowrap = "white-space: nowrap;" if (it["num_lines"] == 1 and len(t_text) <= 44 and (dest_x1 - dest_x0) > 55) else ""
            escaped = _html.escape(t_text)
            css = (
                f"{font_face_css}\n"
                f"body {{ margin: 0; padding: 0; font-family: {font_family_css}; "
                f"font-size: {target_fs:.1f}pt; font-weight: {weight}; {nowrap} "
                f"line-height: 1.16; color: {it['color']}; text-align: {it['align']}; }}"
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
        "tokens_locked": True,
        "blocks_translated": len(all_items),
        "translated_text": "\n".join(full_translated_lines),
        "engine_used": engine_used,
        "mime_type": "application/pdf",
        "data_base64": data_b64,
        "url": "",
    }
