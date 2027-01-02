"""Layout-preserving PPTX translator and PPTX presentation generator.

Handles three PowerPoint workflows cleanly on serverless cloud (zero LibreOffice):
1. In-place `.pptx` → `.pptx` translation: preserves slide themes, backgrounds,
   images, charts, shapes, grouped shapes, tables, colors, font sizes, and notes,
   setting both Latin (`font.name`) and Complex Script (`a:cs`) font tags so
   Indic scripts render properly in PowerPoint, LibreOffice, and Google Slides.
2. Translated PDF / Photo → `.pptx`: embeds each HarfBuzz-rendered PDF page as
   a crisp slide matching the exact page aspect ratio (zero tofu, exact tables).
3. Text / DOCX → `.pptx`: builds a clean branded 16:9 presentation with a cover
   slide and readable content slides.
"""

from __future__ import annotations

import base64
import io
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from modules.module1_voice_ai.backend.gemini_client import generate_text
from modules.module1_voice_ai.backend.translator import resolve_language_metadata, translate_text_detailed

PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

_SKIP_TEXT_RE = re.compile(
    r"^[\s\d\./\\\-:|,;()\[\]{}+=*#•–—_√✓✔&@%$₹€£]+$"
    r"|^https?://\S+$"
    r"|^[\w.\-+]+@[\w.\-]+\.\w+$",
    re.IGNORECASE,
)

_FONT_NAME_BY_LANG = {
    "ta": "Noto Sans Tamil",
    "hi": "Noto Sans Devanagari",
    "mr": "Noto Sans Devanagari",
    "te": "Noto Sans Telugu",
    "kn": "Noto Sans Kannada",
    "bn": "Noto Sans Bengali",
    "en": "Noto Sans",
    "es": "Noto Sans",
    "fr": "Noto Sans",
}


def _script_font_name(target_lang: str) -> str:
    short = (target_lang or "en").split("-")[0].lower()
    return _FONT_NAME_BY_LANG.get(short, "Noto Sans")


def _should_skip_text(text: str) -> bool:
    t = (text or "").strip()
    if not t or len(t) < 2:
        return True
    if _SKIP_TEXT_RE.match(t):
        return True
    return sum(1 for ch in t if ch.isalpha()) < 1


def _set_complex_script_font(run: Any, font_name: str) -> None:
    """Set both Latin font.name and OOXML <a:cs>/<a:ea> font so Indic scripts shape cleanly."""
    try:
        run.font.name = font_name
    except Exception:
        pass
    try:
        from pptx.oxml.ns import qn
        from lxml import etree

        rPr = run._r.get_or_add_rPr()
        for tag in ("a:cs", "a:ea", "a:latin"):
            el = rPr.find(qn(tag))
            if el is None:
                el = etree.SubElement(rPr, qn(tag))
            el.set("typeface", font_name)
    except Exception:
        pass


def _iter_shapes_recursive(shapes: Any):
    """Yield every shape including shapes nested inside GROUP shapes."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    for shape in shapes:
        yield shape
        try:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from _iter_shapes_recursive(shape.shapes)
        except Exception:
            pass


def _batch_translate_strings(
    texts: List[str],
    target_lang: str,
    source_lang: str = "auto",
    batch_size: int = 28,
) -> Tuple[List[str], str]:
    """Translate a list of paragraph strings preserving exact 1:1 count and order."""
    if not texts:
        return [], "empty"

    meta = resolve_language_metadata(target_lang)
    target_name = meta["name"]
    code = meta["code"]
    src_note = f" from {source_lang}" if source_lang and source_lang != "auto" else ""
    results = list(texts)
    engine_used = "gemini:pptx-layout"

    for start in range(0, len(texts), batch_size):
        chunk = texts[start : start + batch_size]
        payload = json.dumps(chunk, ensure_ascii=False)
        prompt = (
            f"Translate each string in this JSON array{src_note} into natural, accurate {target_name} ({code}).\n"
            f"STRICT RULES:\n"
            f"- Return ONLY a valid JSON array of EXACTLY {len(chunk)} strings in the same order.\n"
            f"- Keep numbers, dates, course/product codes, acronyms (CO1, PO2, PSO1, 5G, PDF, AI), emails, and URLs untouched.\n"
            f"- Preserve bullet symbols and punctuation.\n"
            f"- Do NOT merge, split, or drop any element.\n\n"
            f"INPUT:\n{payload}"
        )

        translated_chunk: Optional[List[str]] = None
        for attempt in range(2):
            try:
                raw = generate_text(
                    prompt if attempt == 0 else prompt + "\nREMINDER: Strictly JSON array only.",
                    temperature=0.1,
                    timeout=26.0,
                )
            except Exception as exc:
                print(f"PPTX Gemini batch attempt {attempt + 1} failed: {exc}")
                raw = None
            if not raw:
                continue
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
                cleaned = re.sub(r"\s*```$", "", cleaned)
            try:
                arr = json.loads(cleaned)
            except Exception:
                m = re.search(r"\[[\s\S]*\]", cleaned)
                try:
                    arr = json.loads(m.group(0)) if m else None
                except Exception:
                    arr = None
            if isinstance(arr, list) and len(arr) == len(chunk):
                translated_chunk = [str(item) if item is not None else orig for item, orig in zip(arr, chunk)]
                break

        if translated_chunk is None:
            # Safe per-item fallback via shared translator (handles smaller/offline fallback too)
            joined = "\n\n<<<SEP>>>\n\n".join(chunk)
            fb = translate_text_detailed(text=joined, target_locale=target_lang, source_locale=source_lang or "auto")
            fb_txt = fb.get("translated_text") or ""
            parts = [p.strip() for p in fb_txt.split("<<<SEP>>>")]
            if fb.get("success") and len(parts) == len(chunk):
                translated_chunk = parts
                engine_used = str(fb.get("engine", "fallback-sep"))
            else:
                translated_chunk = []
                for orig in chunk:
                    one = translate_text_detailed(text=orig, target_locale=target_lang, source_locale=source_lang or "auto")
                    translated_chunk.append(one.get("translated_text") or orig if one.get("success") else orig)
                engine_used = "translator-per-paragraph"

        for offset, val in enumerate(translated_chunk):
            results[start + offset] = val

    return results, engine_used


def extract_pptx_text_by_slide(pptx_path: Path) -> Dict[str, Any]:
    """Extract readable text slide-by-slide (shapes, groups, tables, speaker notes)."""
    from pptx import Presentation

    prs = Presentation(str(pptx_path))
    slide_texts: List[str] = []
    for idx, slide in enumerate(prs.slides, start=1):
        lines: List[str] = []
        for shape in _iter_shapes_recursive(slide.shapes):
            if getattr(shape, "has_text_frame", False):
                for p in shape.text_frame.paragraphs:
                    t = p.text.strip()
                    if t:
                        lines.append(t)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    row_cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
                    if row_cells:
                        lines.append(" | ".join(row_cells))
        if lines:
            slide_texts.append(f"=== Slide {idx} ===\n" + "\n".join(lines))

    joined = "\n\n".join(slide_texts)
    return {
        "slide_count": len(prs.slides),
        "slide_texts": slide_texts,
        "extracted_text": joined,
        "word_count": len(joined.split()),
    }


def translate_pptx_in_place(
    *,
    source_pptx_path: Path,
    output_pptx_path: Path,
    target_lang: str,
    source_lang: str = "auto",
) -> Optional[Dict[str, Any]]:
    """Translate a .pptx deck in place, keeping slides, themes, tables, images & charts intact."""
    try:
        from pptx import Presentation
    except ImportError:
        return None

    if not source_pptx_path.exists():
        return None

    prs = Presentation(str(source_pptx_path))
    targets: List[Tuple[int, Any, str]] = []  # (slide_idx, paragraph, original_text)

    for s_idx, slide in enumerate(prs.slides, start=1):
        for shape in _iter_shapes_recursive(slide.shapes):
            if getattr(shape, "has_text_frame", False):
                for p in shape.text_frame.paragraphs:
                    raw = p.text.strip()
                    if raw and not _should_skip_text(raw):
                        targets.append((s_idx, p, raw))
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    for cell in row.cells:
                        for p in cell.text_frame.paragraphs:
                            raw = p.text.strip()
                            if raw and not _should_skip_text(raw):
                                targets.append((s_idx, p, raw))
        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                for p in slide.notes_slide.notes_text_frame.paragraphs:
                    raw = p.text.strip()
                    if raw and not _should_skip_text(raw):
                        targets.append((s_idx, p, raw))
        except Exception:
            pass

    if not targets:
        return None

    originals = [t[2] for t in targets]
    translated_list, engine_used = _batch_translate_strings(originals, target_lang, source_lang)
    # Fail cleanly if nothing actually translated (so caller can fall back honestly)
    changed_count = sum(1 for a, b in zip(originals, translated_list) if a.strip() != b.strip())
    short_src = (source_lang or "").split("-")[0].lower()
    short_tgt = (target_lang or "").split("-")[0].lower()
    if changed_count == 0 and short_src != short_tgt:
        return None

    font_name = _script_font_name(target_lang)
    slide_buckets: Dict[int, List[str]] = {}

    for (s_idx, p, _orig), new_text in zip(targets, translated_list):
        slide_buckets.setdefault(s_idx, []).append(new_text)
        if p.runs:
            first = p.runs[0]
            first.text = new_text
            _set_complex_script_font(first, font_name)
            for extra in p.runs[1:]:
                extra.text = ""
        else:
            p.text = new_text
            if p.runs:
                _set_complex_script_font(p.runs[0], font_name)

    output_pptx_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_pptx_path))

    preview_parts = [
        f"=== Slide {idx} ===\n" + "\n".join(slide_buckets[idx])
        for idx in sorted(slide_buckets.keys())
    ]
    size_bytes = output_pptx_path.stat().st_size
    data_b64 = base64.b64encode(output_pptx_path.read_bytes()).decode("ascii") if size_bytes <= 2_000_000 else None

    return {
        "format": "pptx",
        "filename": output_pptx_path.name,
        "path": str(output_pptx_path),
        "size_bytes": size_bytes,
        "mime_type": PPTX_MIME,
        "slide_count": len(prs.slides),
        "paragraphs_translated": len(targets),
        "layout_preserved": True,
        "font_used": font_name,
        "translated_text": "\n\n".join(preview_parts),
        "engine_used": engine_used,
        "data_base64": data_b64,
        "url": "",
    }


def generate_pptx_from_pdf(
    pdf_path: Path,
    output_pptx_path: Path,
    *,
    dpi: int = 150,
    max_slides: int = 25,
) -> Optional[dict]:
    """Convert each page of the translated HarfBuzz PDF into a crisp exact-aspect PPTX slide."""
    if not pdf_path or not pdf_path.exists():
        return None
    try:
        import pymupdf as fitz
        from pptx import Presentation
        from pptx.util import Inches
    except ImportError:
        return None

    doc = fitz.open(str(pdf_path))
    if len(doc) == 0:
        doc.close()
        return None

    first_rect = doc[0].rect
    aspect = (first_rect.width / first_rect.height) if first_rect.height > 0 else (16.0 / 9.0)
    # Choose clean PowerPoint slide size matching PDF/photo orientation
    if aspect >= 1.0:
        slide_w = 10.0
        slide_h = max(4.5, min(10.0, slide_w / aspect))
    else:
        slide_h = 10.0
        slide_w = max(4.5, min(10.0, slide_h * aspect))

    prs = Presentation()
    prs.slide_width = Inches(slide_w)
    prs.slide_height = Inches(slide_h)
    blank_layout = prs.slide_layouts[6]

    count = min(len(doc), max_slides)
    for pno in range(count):
        page = doc[pno]
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        img_bytes = pix.tobytes("png")
        p_aspect = (pix.width / pix.height) if pix.height > 0 else aspect

        if p_aspect >= slide_w / slide_h:
            pic_w = slide_w
            pic_h = slide_w / p_aspect
        else:
            pic_h = slide_h
            pic_w = slide_h * p_aspect

        left = (slide_w - pic_w) / 2.0
        top = (slide_h - pic_h) / 2.0

        slide = prs.slides.add_slide(blank_layout)
        slide.shapes.add_picture(io.BytesIO(img_bytes), Inches(left), Inches(top), width=Inches(pic_w), height=Inches(pic_h))

    doc.close()
    output_pptx_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_pptx_path))

    size_bytes = output_pptx_path.stat().st_size
    data_b64 = base64.b64encode(output_pptx_path.read_bytes()).decode("ascii") if size_bytes <= 2_000_000 else None
    return {
        "format": "pptx",
        "filename": output_pptx_path.name,
        "path": str(output_pptx_path),
        "size_bytes": size_bytes,
        "mime_type": PPTX_MIME,
        "slide_count": count,
        "data_base64": data_b64,
        "url": "",
    }


def _chunk_text_for_slides(text: str, max_lines: int = 10, max_chars: int = 620) -> List[Tuple[str, str]]:
    """Split text into (heading, body) slide chunks honoring === Slide N === markers."""
    cleaned = (text or "").strip()
    if not cleaned:
        return [("Translated Content", "")]

    if "=== Slide " in cleaned:
        slides_out: List[Tuple[str, str]] = []
        blocks = re.split(r"===\s*(Slide\s+\d+)\s*===", cleaned)
        # blocks: [pre, 'Slide 1', content1, 'Slide 2', content2, ...]
        for i in range(1, len(blocks) - 1, 2):
            heading = blocks[i].strip()
            body = blocks[i + 1].strip()
            if body:
                slides_out.append((heading, body))
        if slides_out:
            return slides_out

    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    chunks: List[Tuple[str, str]] = []
    cur: List[str] = []
    cur_len = 0
    for ln in lines:
        if cur and (len(cur) >= max_lines or cur_len + len(ln) > max_chars):
            chunks.append((f"Section {len(chunks) + 1}", "\n".join(cur)))
            cur = []
            cur_len = 0
        cur.append(ln)
        cur_len += len(ln)
    if cur:
        chunks.append((f"Section {len(chunks) + 1}", "\n".join(cur)))
    return chunks or [("Translated Content", cleaned)]


def generate_pptx_from_text(
    translated_text: str,
    output_pptx_path: Path,
    *,
    title: str = "Translated Document",
    target_lang: str = "ta-IN",
    source_lang: str = "auto",
) -> Optional[dict]:
    """Generate a clean branded 16:9 PowerPoint presentation from translated text."""
    try:
        from pptx import Presentation
        from pptx.dml.color import RGBColor
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt
    except ImportError:
        return None

    font_name = _script_font_name(target_lang)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # --- Cover Slide ---
    cover = prs.slides.add_slide(blank)
    bg = cover.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = RGBColor(30, 27, 75)  # Deep Indigo #1e1b4b
    bg.line.fill.background()

    accent = cover.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(6.65), Inches(13.333), Inches(0.85))
    accent.fill.solid()
    accent.fill.fore_color.rgb = RGBColor(13, 148, 136)  # Teal #0d9488
    accent.line.fill.background()

    tb_brand = cover.shapes.add_textbox(Inches(0.9), Inches(1.4), Inches(11.5), Inches(0.6))
    p_b = tb_brand.text_frame.paragraphs[0]
    r_b = p_b.add_run()
    r_b.text = "VOXTEL GLOBAL · TRANSLATED PRESENTATION"
    r_b.font.size = Pt(14)
    r_b.font.bold = True
    r_b.font.color.rgb = RGBColor(165, 180, 252)
    _set_complex_script_font(r_b, "Noto Sans")

    tb_title = cover.shapes.add_textbox(Inches(0.9), Inches(2.25), Inches(11.5), Inches(2.1))
    tf_t = tb_title.text_frame
    tf_t.word_wrap = True
    p_t = tf_t.paragraphs[0]
    r_t = p_t.add_run()
    r_t.text = Path(title).stem or title
    r_t.font.size = Pt(38)
    r_t.font.bold = True
    r_t.font.color.rgb = RGBColor(255, 255, 255)
    _set_complex_script_font(r_t, font_name)

    meta = resolve_language_metadata(target_lang)
    tb_sub = cover.shapes.add_textbox(Inches(0.9), Inches(4.5), Inches(11.5), Inches(0.8))
    p_s = tb_sub.text_frame.paragraphs[0]
    r_s = p_s.add_run()
    r_s.text = f"Source: {source_lang}  →  Target: {meta['name']} ({meta['code']})"
    r_s.font.size = Pt(18)
    r_s.font.color.rgb = RGBColor(224, 231, 255)
    _set_complex_script_font(r_s, "Noto Sans")

    # --- Content Slides ---
    sections = _chunk_text_for_slides(translated_text)[:30]
    total_slides = len(sections) + 1
    for i, (heading, body) in enumerate(sections, start=2):
        slide = prs.slides.add_slide(blank)

        # Light background
        s_bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
        s_bg.fill.solid()
        s_bg.fill.fore_color.rgb = RGBColor(248, 250, 255)
        s_bg.line.fill.background()

        # Top header bar
        hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
        hdr.fill.solid()
        hdr.fill.fore_color.rgb = RGBColor(49, 46, 129)
        hdr.line.fill.background()

        tb_h = slide.shapes.add_textbox(Inches(0.75), Inches(0.24), Inches(11.0), Inches(0.6))
        p_h = tb_h.text_frame.paragraphs[0]
        r_h = p_h.add_run()
        r_h.text = heading
        r_h.font.size = Pt(22)
        r_h.font.bold = True
        r_h.font.color.rgb = RGBColor(255, 255, 255)
        _set_complex_script_font(r_h, font_name)

        # Content card
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.65), Inches(1.4), Inches(12.0), Inches(5.3))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(255, 255, 255)
        card.line.color.rgb = RGBColor(223, 229, 245)

        tb_body = slide.shapes.add_textbox(Inches(1.0), Inches(1.7), Inches(11.3), Inches(4.75))
        tf_b = tb_body.text_frame
        tf_b.word_wrap = True
        lines = [ln for ln in body.splitlines() if ln.strip()]
        for l_idx, ln in enumerate(lines):
            p = tf_b.paragraphs[0] if l_idx == 0 else tf_b.add_paragraph()
            p.space_after = Pt(8)
            r = p.add_run()
            r.text = ln
            r.font.size = Pt(16 if len(body) < 420 else 13.5)
            r.font.color.rgb = RGBColor(17, 24, 52)
            _set_complex_script_font(r, font_name)

        # Footer
        tb_f = slide.shapes.add_textbox(Inches(0.75), Inches(6.95), Inches(11.8), Inches(0.4))
        p_f = tb_f.text_frame.paragraphs[0]
        r_f = p_f.add_run()
        r_f.text = f"VoxTel Global · {meta['name']} ({meta['code']}) · Slide {i} of {total_slides}"
        r_f.font.size = Pt(10.5)
        r_f.font.color.rgb = RGBColor(93, 105, 140)
        _set_complex_script_font(r_f, "Noto Sans")

    output_pptx_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_pptx_path))

    size_bytes = output_pptx_path.stat().st_size
    data_b64 = base64.b64encode(output_pptx_path.read_bytes()).decode("ascii") if size_bytes <= 2_000_000 else None
    return {
        "format": "pptx",
        "filename": output_pptx_path.name,
        "path": str(output_pptx_path),
        "size_bytes": size_bytes,
        "mime_type": PPTX_MIME,
        "slide_count": total_slides,
        "font_used": font_name,
        "data_base64": data_b64,
        "url": "",
    }
