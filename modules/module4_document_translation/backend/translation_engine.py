"""Translation engine for documents with layout preservation."""

from __future__ import annotations

import base64
import json
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Optional, Tuple

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir
from modules.module1_voice_ai.backend.translator import translate_text_detailed

MAX_CHUNK_CHARS = 2400
MAX_CHUNKS_PER_DOC = 18  # Keeps large 50+ page PDFs inside Vercel's 60s maxDuration


def _split_into_chunks(text: str, max_chars: int = MAX_CHUNK_CHARS) -> List[str]:
    """Split long documents cleanly on paragraph/line boundaries."""
    cleaned = (text or "").strip()
    if len(cleaned) <= max_chars:
        return [cleaned] if cleaned else []
    paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    if len(paragraphs) == 1:
        paragraphs = [p.strip() for p in cleaned.split("\n") if p.strip()]
    chunks: List[str] = []
    cur = ""
    for para in paragraphs:
        # Handle single giant paragraph safely
        while len(para) > max_chars:
            if cur:
                chunks.append(cur)
                cur = ""
            cut = para.rfind(" ", 0, max_chars)
            if cut < max_chars // 2:
                cut = max_chars
            chunks.append(para[:cut].strip())
            para = para[cut:].strip()
        if not para:
            continue
        if len(cur) + len(para) + 2 <= max_chars:
            cur = f"{cur}\n\n{para}" if cur else para
        else:
            if cur:
                chunks.append(cur)
            cur = para
    if cur:
        chunks.append(cur)
    return chunks


def _translate_chunked(
    text: str, target_lang: str, source_lang: str
) -> Tuple[str, bool, str, int, int, bool]:
    """Translate long multi-page documents in parallel chunks without timing out."""
    all_chunks = _split_into_chunks(text, MAX_CHUNK_CHARS)
    if not all_chunks:
        return "", False, "empty", 0, 0, False

    truncated = len(all_chunks) > MAX_CHUNKS_PER_DOC
    chunks = all_chunks[:MAX_CHUNKS_PER_DOC]
    src = source_lang if source_lang and source_lang != "auto" else "auto"

    def _run_one(idx_chunk: Tuple[int, str]):
        idx, ch = idx_chunk
        res = translate_text_detailed(text=ch, target_locale=target_lang, source_locale=src)
        return idx, res

    ordered = [None] * len(chunks)
    engines: List[str] = []
    ok_count = 0

    max_workers = min(4, len(chunks))
    if max_workers <= 1:
        _, r0 = _run_one((0, chunks[0]))
        ordered[0] = r0.get("translated_text") or chunks[0]
        if r0.get("success"):
            ok_count = 1
            engines.append(str(r0.get("engine", "gemini")))
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = [pool.submit(_run_one, (i, ch)) for i, ch in enumerate(chunks)]
            for fut in as_completed(futs):
                try:
                    idx, r = fut.result()
                    ordered[idx] = r.get("translated_text") or chunks[idx]
                    if r.get("success"):
                        ok_count += 1
                        eng = str(r.get("engine", "gemini"))
                        if eng not in engines:
                            engines.append(eng)
                except Exception:
                    pass
        for i in range(len(chunks)):
            if ordered[i] is None:
                ordered[i] = chunks[i]

    joined = "\n\n".join(x for x in ordered if x)
    if truncated:
        joined += (
            f"\n\n[Note: Translated the first {len(chunks)} of {len(all_chunks)} sections "
            "to finish within cloud timeout. Split larger PDFs for full coverage.]"
        )
    return joined, ok_count > 0, (engines[0] if engines else "fallback_echo"), ok_count, len(all_chunks), truncated


def _encode_inline_download(path: Path, max_bytes: int = 2_000_000) -> Optional[str]:
    """Attach base64 payload so downloads work across ephemeral Vercel serverless containers."""
    try:
        if path.exists() and path.stat().st_size <= max_bytes:
            return base64.b64encode(path.read_bytes()).decode("ascii")
    except Exception:
        pass
    return None


def _safe_stem(original_filename: str) -> str:
    import re as _re
    stem = Path(original_filename or "document").stem
    cleaned = _re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-")
    return cleaned[:64] or "document"


class DocumentTranslationEngine:
    """Translate documents while preserving layout and formatting."""

    def __init__(self):
        self.output_dir = get_module_output_dir("module4_document_translation") / "translated"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def translate_document(
        self,
        document_id: str,
        extracted_text: str,
        source_language: str,
        target_languages: List[str],
        output_formats: List[str] = ["pdf", "docx", "txt"],
        preserve_layout: bool = True,
        original_filename: str = "document",
        source_file_path: Optional[str] = None,
    ) -> dict:
        """
        Translate document text into multiple target languages.
        
        Args:
            document_id: Unique document identifier
            extracted_text: Text extracted from OCR
            source_language: Source language code
            target_languages: List of target language codes
            output_formats: Output file formats
            preserve_layout: Whether to preserve original layout
            original_filename: Original document filename
            
        Returns:
            dict with translation results
        """
        results = {
            "document_id": document_id,
            "source_language": source_language,
            "source_text": extracted_text,
            "translations": [],
            "success": True,
        }
        
        for target_lang in target_languages:
            try:
                norm_formats = []
                for f in output_formats:
                    nf = "jpg" if f == "jpeg" else ("pptx" if f == "ppt" else f)
                    if nf not in norm_formats:
                        norm_formats.append(nf)

                layout_pdf_meta: Optional[dict] = None
                layout_pptx_meta: Optional[dict] = None
                layout_warning: Optional[str] = None
                src_p = Path(source_file_path) if source_file_path else None
                base_name = _safe_stem(original_filename)
                out_pdf_name = f"{document_id}_{base_name}_{target_lang}.pdf"
                out_pdf_path = self.output_dir / out_pdf_name
                out_pptx_name = f"{document_id}_{base_name}_{target_lang}.pptx"
                out_pptx_path = self.output_dir / out_pptx_name
                want_pdf_or_jpg = any(f in {"pdf", "jpg"} for f in norm_formats) or (
                    "pptx" in norm_formats
                    and src_p is not None
                    and src_p.suffix.lower() in {".pdf", ".jpg", ".jpeg", ".png", ".webp"}
                )

                if (
                    preserve_layout
                    and want_pdf_or_jpg
                    and src_p
                    and src_p.exists()
                    and src_p.suffix.lower() == ".pdf"
                ):
                    try:
                        from modules.module4_document_translation.backend.pdf_layout_translator import (
                            translate_pdf_in_place,
                        )
                        layout_pdf_meta = translate_pdf_in_place(
                            source_pdf_path=src_p,
                            output_pdf_path=out_pdf_path,
                            target_lang=target_lang,
                            source_lang=source_language,
                        )
                        if layout_pdf_meta:
                            layout_pdf_meta["url"] = f"/api/document/{document_id}/download/{out_pdf_name}"
                        else:
                            layout_warning = "PDF had no selectable text (scanned PDF); translated via OCR + HarfBuzz PDF."
                    except Exception as lp_err:
                        layout_warning = f"Layout preservation fell back to standard PDF: {lp_err}"
                        print(f"In-place PDF layout translation fallback: {lp_err}")
                        layout_pdf_meta = None
                elif (
                    preserve_layout
                    and want_pdf_or_jpg
                    and src_p
                    and src_p.exists()
                    and src_p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
                ):
                    try:
                        from modules.module4_document_translation.backend.image_layout_translator import (
                            translate_image_in_place,
                        )
                        layout_pdf_meta = translate_image_in_place(
                            source_image_path=src_p,
                            output_pdf_path=out_pdf_path,
                            target_lang=target_lang,
                            source_lang=source_language,
                        )
                        if layout_pdf_meta:
                            layout_pdf_meta["url"] = f"/api/document/{document_id}/download/{out_pdf_name}"
                        else:
                            layout_warning = "Vision box detection could not isolate phrases; used clean text translation instead."
                    except Exception as il_err:
                        layout_warning = f"Photo layout overlay fell back to text PDF: {il_err}"
                        print(f"In-place image layout translation fallback: {il_err}")
                        layout_pdf_meta = None
                elif (
                    preserve_layout
                    and "pptx" in norm_formats
                    and src_p
                    and src_p.exists()
                    and src_p.suffix.lower() == ".pptx"
                ):
                    try:
                        from modules.module4_document_translation.backend.pptx_layout_translator import (
                            translate_pptx_in_place,
                        )
                        layout_pptx_meta = translate_pptx_in_place(
                            source_pptx_path=src_p,
                            output_pptx_path=out_pptx_path,
                            target_lang=target_lang,
                            source_lang=source_language,
                        )
                        if layout_pptx_meta:
                            layout_pptx_meta["url"] = f"/api/document/{document_id}/download/{out_pptx_name}"
                        else:
                            layout_warning = "In-place PPTX layout translation returned no changes; built a clean translated slide deck instead."
                    except Exception as px_err:
                        layout_warning = f"PPTX layout translation fell back to rebuilt slides: {px_err}"
                        print(f"In-place PPTX layout translation fallback: {px_err}")
                        layout_pptx_meta = None

                active_layout_meta = layout_pdf_meta or layout_pptx_meta
                if active_layout_meta and active_layout_meta.get("translated_text"):
                    translated_text = active_layout_meta["translated_text"]
                    ok = True
                    engine_used = active_layout_meta.get("engine_used", "gemini:layout-json")
                    chunks_ok = 1
                    chunks_total = 1
                    truncated = False
                else:
                    (
                        translated_text,
                        ok,
                        engine_used,
                        chunks_ok,
                        chunks_total,
                        truncated,
                    ) = _translate_chunked(extracted_text, target_lang, source_language)

                if not ok:
                    results["translations"].append({
                        "language": target_lang,
                        "success": False,
                        "engine_used": engine_used,
                        "chunks_translated": chunks_ok,
                        "chunks_total": chunks_total,
                        "error": (
                            f"Translation engine could not translate this document into {target_lang} "
                            "(check GEMINI_API_KEY / quota or try a smaller PDF)."
                        ),
                    })
                    continue

                # Ensure we have a PDF file on disk when generating JPG output (or PDF/photo -> PPTX)
                pdf_path_for_jpg: Optional[Path] = None
                pdf_meta_obj: Optional[dict] = None
                if layout_pdf_meta:
                    pdf_path_for_jpg = Path(layout_pdf_meta["path"])
                    pdf_meta_obj = {
                        k: v for k, v in layout_pdf_meta.items() if k not in {"translated_text", "engine_used"}
                    }
                elif "pdf" in norm_formats or "jpg" in norm_formats:
                    pdf_meta_obj = await self._generate_pdf(
                        document_id, target_lang, translated_text, original_filename, preserve_layout
                    )
                    if pdf_meta_obj and pdf_meta_obj.get("path"):
                        pdf_path_for_jpg = Path(pdf_meta_obj["path"])

                # Generate requested output files
                lang_outputs = []
                for output_format in norm_formats:
                    if output_format == "txt":
                        output_file = await self._generate_txt(
                            document_id, target_lang, translated_text, original_filename
                        )
                    elif output_format == "pdf":
                        output_file = pdf_meta_obj
                    elif output_format == "jpg":
                        output_file = (
                            self._generate_jpg_from_pdf(document_id, target_lang, pdf_path_for_jpg, original_filename)
                            if pdf_path_for_jpg
                            else None
                        )
                    elif output_format == "pptx":
                        if layout_pptx_meta:
                            output_file = {
                                k: v for k, v in layout_pptx_meta.items() if k not in {"translated_text", "engine_used"}
                            }
                        elif layout_pdf_meta and pdf_path_for_jpg:
                            from modules.module4_document_translation.backend.pptx_layout_translator import (
                                generate_pptx_from_pdf,
                            )
                            output_file = generate_pptx_from_pdf(pdf_path_for_jpg, out_pptx_path)
                            if output_file:
                                output_file["url"] = f"/api/document/{document_id}/download/{out_pptx_name}"
                        else:
                            from modules.module4_document_translation.backend.pptx_layout_translator import (
                                generate_pptx_from_text,
                            )
                            output_file = generate_pptx_from_text(
                                translated_text,
                                out_pptx_path,
                                title=original_filename,
                                target_lang=target_lang,
                                source_lang=source_language,
                            )
                            if output_file:
                                output_file["url"] = f"/api/document/{document_id}/download/{out_pptx_name}"
                    elif output_format == "docx":
                        output_file = await self._generate_docx(
                            document_id, target_lang, translated_text, original_filename, preserve_layout
                        )
                    else:
                        continue

                    if output_file:
                        lang_outputs.append(output_file)

                results["translations"].append({
                    "language": target_lang,
                    "success": True,
                    "engine_used": engine_used,
                    "layout_preserved": bool(layout_pdf_meta or layout_pptx_meta),
                    "layout_warning": layout_warning,
                    "chunks_translated": chunks_ok,
                    "chunks_total": chunks_total,
                    "truncated": truncated,
                    "translated_text": translated_text,
                    "word_count": len(translated_text.split()),
                    "files": lang_outputs,
                })

            except Exception as e:
                results["translations"].append({
                    "language": target_lang,
                    "success": False,
                    "error": str(e),
                })

        results["success"] = any(t.get("success") for t in results["translations"])
        # Save translation metadata without bloating JSON with base64
        meta_copy = dict(results)
        meta_copy["translations"] = [
            {
                **t,
                "files": [{k: v for k, v in f.items() if k != "data_base64"} for f in t.get("files", [])],
            }
            for t in results["translations"]
        ]
        metadata_path = self.output_dir / f"{document_id}_translations.json"
        metadata_path.write_text(json.dumps(meta_copy, indent=2, ensure_ascii=False), encoding="utf-8")

        return results

    def _generate_jpg_from_pdf(
        self,
        document_id: str,
        target_lang: str,
        pdf_path: Path,
        original_filename: str,
        dpi: int = 160,
        max_pages: int = 3,
    ) -> Optional[dict]:
        """Render the translated PDF (exact layout + HarfBuzz Indic shaping) to a crisp JPG image."""
        if not pdf_path or not pdf_path.exists():
            return None
        try:
            import io as _io
            import pymupdf as fitz
            from PIL import Image

            doc = fitz.open(str(pdf_path))
            if len(doc) == 0:
                doc.close()
                return None

            pages_pil = []
            for pno in range(min(len(doc), max_pages)):
                pix = doc[pno].get_pixmap(dpi=dpi, alpha=False)
                img = Image.open(_io.BytesIO(pix.tobytes("png"))).convert("RGB")
                pages_pil.append(img)
            doc.close()

            if len(pages_pil) == 1:
                final_img = pages_pil[0]
            else:
                max_w = max(im.width for im in pages_pil)
                total_h = sum(im.height for im in pages_pil) + 12 * (len(pages_pil) - 1)
                final_img = Image.new("RGB", (max_w, total_h), (245, 247, 252))
                y = 0
                for im in pages_pil:
                    final_img.paste(im, ((max_w - im.width) // 2, y))
                    y += im.height + 12

            base_name = _safe_stem(original_filename)
            filename = f"{document_id}_{base_name}_{target_lang}.jpg"
            output_path = self.output_dir / filename
            final_img.save(str(output_path), format="JPEG", quality=92, optimize=True)

            return {
                "format": "jpg",
                "filename": filename,
                "path": str(output_path),
                "size_bytes": output_path.stat().st_size,
                "mime_type": "image/jpeg",
                "width": final_img.width,
                "height": final_img.height,
                "data_base64": _encode_inline_download(output_path),
                "url": f"/api/document/{document_id}/download/{filename}",
            }
        except Exception as je:
            print(f"JPG rendering error: {je}")
            return None

    async def _generate_txt(
        self,
        document_id: str,
        target_lang: str,
        translated_text: str,
        original_filename: str,
    ) -> dict:
        """Generate plain text file."""
        base_name = Path(original_filename).stem
        filename = f"{document_id}_{base_name}_{target_lang}.txt"
        output_path = self.output_dir / filename
        
        output_path.write_text(translated_text, encoding="utf-8")
        
        return {
            "format": "txt",
            "filename": filename,
            "path": str(output_path),
            "size_bytes": output_path.stat().st_size,
            "mime_type": "text/plain;charset=utf-8",
            "data_base64": _encode_inline_download(output_path),
            "url": f"/api/document/{document_id}/download/{filename}",
        }

    def _find_bundled_fonts(self, target_lang: str = "") -> tuple[Optional[Path], Optional[Path], str]:
        """Return (primary_font_path, fallback_latin_path, primary_font_name) using bundled Noto TTFs."""
        fonts_dir = Path(__file__).resolve().parent / "fonts"
        latin_candidates = [
            fonts_dir / "NotoSans-Regular.ttf",
            Path("C:/Windows/Fonts/Nirmala.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
        latin_font = next((p for p in latin_candidates if p.exists()), None)

        short = (target_lang or "").split("-")[0].lower()
        script_map = {
            "ta": ("NotoSansTamil", "NotoSansTamil-Regular.ttf"),
            "hi": ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf"),
            "mr": ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf"),
            "ne": ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf"),
            "sa": ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf"),
            "te": ("NotoSansTelugu", "NotoSansTelugu-Regular.ttf"),
            "kn": ("NotoSansKannada", "NotoSansKannada-Regular.ttf"),
            "bn": ("NotoSansBengali", "NotoSansBengali-Regular.ttf"),
            "as": ("NotoSansBengali", "NotoSansBengali-Regular.ttf"),
        }
        if short in script_map:
            fname, filename = script_map[short]
            bundled = fonts_dir / filename
            if bundled.exists():
                return (bundled, latin_font, fname)
            sys_linux = Path(f"/usr/share/fonts/truetype/noto/{filename}")
            if sys_linux.exists():
                return (sys_linux, latin_font, fname)
            nirmala = Path("C:/Windows/Fonts/Nirmala.ttf")
            if nirmala.exists():
                return (nirmala, latin_font, "VoxTelNirmala")

        # Auto-detect script inside text when target code is generic/non-mapped
        if latin_font:
            return (latin_font, None, latin_font.stem)
        return (None, None, "Helvetica")

    def _detect_script_font_for_text(self, text: str, target_lang: str = "") -> list[tuple[str, Path]]:
        """Return ordered list of bundled script fonts needed for any mixed-language text."""
        fonts_dir = Path(__file__).resolve().parent / "fonts"
        needed: list[tuple[str, Path]] = []
        checks = [
            ("NotoSansTamil", "NotoSansTamil-Regular.ttf", lambda c: "\u0B80" <= c <= "\u0BFF"),
            ("NotoSansDevanagari", "NotoSansDevanagari-Regular.ttf", lambda c: "\u0900" <= c <= "\u097F"),
            ("NotoSansTelugu", "NotoSansTelugu-Regular.ttf", lambda c: "\u0C00" <= c <= "\u0C7F"),
            ("NotoSansKannada", "NotoSansKannada-Regular.ttf", lambda c: "\u0C80" <= c <= "\u0CFF"),
            ("NotoSansBengali", "NotoSansBengali-Regular.ttf", lambda c: "\u0980" <= c <= "\u09FF"),
        ]
        short = (target_lang or "").split("-")[0].lower()
        target_prefix = {"ta": "NotoSansTamil", "hi": "NotoSansDevanagari", "mr": "NotoSansDevanagari",
                         "te": "NotoSansTelugu", "kn": "NotoSansKannada", "bn": "NotoSansBengali"}.get(short)
        for name, fname, pred in checks:
            fpath = fonts_dir / fname
            if fpath.exists() and (name == target_prefix or any(pred(ch) for ch in text)):
                needed.append((name, fpath))
        latin = fonts_dir / "NotoSans-Regular.ttf"
        if latin.exists():
            needed.append(("NotoSans", latin))
        return needed

    def _find_unicode_font(self, target_lang: str = "") -> Optional[tuple[str, str]]:
        """Locate a TTF font supporting Indic/multilingual scripts when available."""
        primary, latin, name = self._find_bundled_fonts(target_lang)
        if primary:
            return (name, str(primary))
        if latin:
            return (latin.stem, str(latin))
        return None

    async def _generate_pdf(
        self,
        document_id: str,
        target_lang: str,
        translated_text: str,
        original_filename: str,
        preserve_layout: bool,
    ) -> dict:
        """Generate Unicode PDF with real HarfBuzz Indic shaping (fpdf2 + uharfbuzz + bundled Noto TTFs)."""
        base_name = Path(original_filename).stem
        filename = f"{document_id}_{base_name}_{target_lang}.pdf"
        output_path = self.output_dir / filename

        # Primary: fpdf2 + uharfbuzz (shapes Tamil/Hindi/Telugu/Kannada/Bengali vowel signs properly on Vercel Linux!)
        try:
            from fpdf import FPDF

            script_fonts = self._detect_script_font_for_text(translated_text, target_lang)
            if script_fonts:
                pdf = FPDF(orientation="P", unit="mm", format="A4")
                pdf.set_margins(18, 18, 18)
                pdf.set_auto_page_break(auto=True, margin=18)
                pdf.add_page()

                # Enable HarfBuzz shaping when uharfbuzz is available
                shaping_enabled = False
                try:
                    import uharfbuzz  # noqa: F401
                    pdf.set_text_shaping(use_shaping_engine=True)
                    shaping_enabled = True
                except Exception as se:
                    print(f"HarfBuzz shaping unavailable, using unshaped TTF: {se}")

                registered = []
                for fname, fpath in script_fonts:
                    pdf.add_font(fname, "", str(fpath))
                    registered.append(fname)

                # Always put NotoSans (Latin/numbers/symbols) first for clean title & mixed English text,
                # with script-specific Indic fonts as fallback (or vice versa cleanly handled per line).
                base_family = "NotoSans" if "NotoSans" in registered else registered[0]
                fallbacks = [fn for fn in registered if fn != base_family]
                if fallbacks:
                    pdf.set_fallback_fonts(fallbacks, exact_match=False)

                # Title & meta header
                pdf.set_font(base_family, size=15)
                pdf.set_text_color(49, 46, 129)
                pdf.multi_cell(0, 8, text=f"VoxTel Global · Translated Document ({target_lang.upper()})", new_x="LMARGIN", new_y="NEXT")

                pdf.set_font(base_family, size=9)
                pdf.set_text_color(100, 116, 139)
                pdf.multi_cell(0, 5.5, text=f"Source file: {original_filename}  |  Document ID: {document_id}", new_x="LMARGIN", new_y="NEXT")
                pdf.ln(3)
                pdf.set_draw_color(199, 210, 254)
                pdf.line(18, pdf.get_y(), 192, pdf.get_y())
                pdf.ln(5)

                # Body paragraphs — shape every line accurately (zero tofu boxes)
                pdf.set_font(base_family, size=11.5)
                pdf.set_text_color(17, 24, 52)
                usable_w = pdf.w - pdf.l_margin - pdf.r_margin
                for raw_line in translated_text.splitlines():
                    line = raw_line.strip()
                    if not line:
                        pdf.ln(4)
                        continue
                    pdf.multi_cell(usable_w, 7, text=line, new_x="LMARGIN", new_y="NEXT", wrapmode="WORD")

                pdf.output(str(output_path))
                return {
                    "format": "pdf",
                    "filename": filename,
                    "path": str(output_path),
                    "size_bytes": output_path.stat().st_size,
                    "font_used": "+".join(registered) + (" (harfbuzz)" if shaping_enabled else ""),
                    "unicode_pdf": True,
                    "harfbuzz_shaped": shaping_enabled,
                    "mime_type": "application/pdf",
                    "data_base64": _encode_inline_download(output_path),
                    "url": f"/api/document/{document_id}/download/{filename}",
                }
        except Exception as fe:
            print(f"fpdf2 PDF generation fallback triggered: {fe}")

        # Secondary fallback: ReportLab with bundled Noto TTFs
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.lib import colors

            font_name = "Helvetica"
            font_info = self._find_unicode_font(target_lang)
            if font_info:
                reg_name, font_path = font_info
                try:
                    if reg_name not in pdfmetrics.getRegisteredFontNames():
                        pdfmetrics.registerFont(TTFont(reg_name, font_path))
                    font_name = reg_name
                except Exception as fe:
                    print(f"Unicode font registration warning ({font_path}): {fe}")

            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                leftMargin=0.75 * inch,
                rightMargin=0.75 * inch,
                topMargin=0.75 * inch,
                bottomMargin=0.75 * inch,
            )
            story = []
            styles = getSampleStyleSheet()

            title_style = ParagraphStyle(
                "VoxTelTitle",
                parent=styles["Heading1"],
                fontName=font_name,
                fontSize=16,
                leading=22,
                textColor=colors.HexColor("#312e81"),
                spaceAfter=10,
            )
            meta_style = ParagraphStyle(
                "VoxTelMeta",
                parent=styles["Normal"],
                fontName=font_name,
                fontSize=9,
                leading=13,
                textColor=colors.HexColor("#64748b"),
                spaceAfter=16,
            )
            custom_style = ParagraphStyle(
                "VoxTelBody",
                parent=styles["Normal"],
                fontName=font_name,
                fontSize=11.5,
                leading=17,
                textColor=colors.HexColor("#111834"),
                alignment=0,
                spaceAfter=10,
            )

            safe_name = original_filename.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(f"VoxTel Global · Translated Document ({target_lang.upper()})", title_style))
            story.append(Paragraph(f"Source file: {safe_name}  |  Document ID: {document_id}", meta_style))

            paragraphs = translated_text.split("\n\n")
            for para in paragraphs:
                if para.strip():
                    para_escaped = (
                        para.strip()
                        .replace("&", "&amp;")
                        .replace("<", "&lt;")
                        .replace(">", "&gt;")
                        .replace("\n", "<br/>")
                    )
                    story.append(Paragraph(para_escaped, custom_style))
                    story.append(Spacer(1, 0.12 * inch))

            doc.build(story)

            return {
                "format": "pdf",
                "filename": filename,
                "path": str(output_path),
                "size_bytes": output_path.stat().st_size,
                "font_used": font_name,
                "unicode_pdf": font_name != "Helvetica",
                "harfbuzz_shaped": False,
                "mime_type": "application/pdf",
                "data_base64": _encode_inline_download(output_path),
                "url": f"/api/document/{document_id}/download/{filename}",
            }

        except ImportError:
            return await self._generate_txt(document_id, target_lang, translated_text, original_filename)
        except Exception as e:
            print(f"PDF generation error: {e}")
            return await self._generate_txt(document_id, target_lang, translated_text, original_filename)

    async def _generate_docx(
        self,
        document_id: str,
        target_lang: str,
        translated_text: str,
        original_filename: str,
        preserve_layout: bool,
    ) -> dict:
        """Generate DOCX file with translated text."""
        try:
            from docx import Document
            from docx.shared import Pt
            
            base_name = Path(original_filename).stem
            filename = f"{document_id}_{base_name}_{target_lang}.docx"
            output_path = self.output_dir / filename
            
            # Create document
            doc = Document()
            
            # Add title
            title = doc.add_heading(f"Translated Document - {target_lang.upper()}", level=1)
            
            # Split text into paragraphs
            paragraphs = translated_text.split("\n\n")
            
            for para_text in paragraphs:
                if para_text.strip():
                    p = doc.add_paragraph(para_text.strip())
                    # Set font size
                    for run in p.runs:
                        run.font.size = Pt(12)
            
            # Save document
            doc.save(str(output_path))
            
            return {
                "format": "docx",
                "filename": filename,
                "path": str(output_path),
                "size_bytes": output_path.stat().st_size,
                "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "data_base64": _encode_inline_download(output_path),
                "url": f"/api/document/{document_id}/download/{filename}",
            }
            
        except ImportError:
            # Fallback to text if python-docx not available
            return await self._generate_txt(document_id, target_lang, translated_text, original_filename)
        except Exception as e:
            print(f"DOCX generation error: {e}")
            # Fallback to text
            return await self._generate_txt(document_id, target_lang, translated_text, original_filename)

    def get_translation_result(self, document_id: str) -> Optional[dict]:
        """Retrieve translation result metadata."""
        metadata_path = self.output_dir / f"{document_id}_translations.json"
        
        if not metadata_path.exists():
            return None
        
        try:
            return json.loads(metadata_path.read_text(encoding="utf-8"))
        except Exception:
            return None


# Global translation engine instance
translation_engine = DocumentTranslationEngine()
