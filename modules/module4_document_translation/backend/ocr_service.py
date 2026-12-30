"""OCR service using Google Gemini Vision/Document OCR (primary), PyPDF2 text extraction, and Tesseract fallback."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import List, Optional

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir, settings


class OCRService:
    """Optical Character Recognition & PDF text extraction service."""

    def __init__(self) -> None:
        self.output_dir = get_module_output_dir("module4_document_translation") / "ocr_cache"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.gemini_available = settings.gemini_configured

    def extract_text_from_image(
        self,
        image_path: Path,
        language_hint: Optional[str] = None,
        engine: str = "gemini",
    ) -> dict:
        """Extract text from an image using Gemini Vision (primary) or Tesseract fallback."""
        ocr_id = uuid.uuid4().hex[:8]
        if engine in {"gemini", "auto"} and settings.gemini_configured:
            result = self._ocr_with_gemini(image_path, language_hint)
            result["ocr_id"] = ocr_id
            if result.get("success") and result.get("extracted_text"):
                return result

        tess_result = self._ocr_with_tesseract(image_path, language_hint)
        tess_result["ocr_id"] = ocr_id
        return tess_result

    def _ocr_with_gemini(self, image_path: Path, language_hint: Optional[str] = None) -> dict:
        """Extract text from an image using Google Gemini Interactions API."""
        try:
            from modules.module1_voice_ai.backend.gemini_client import generate_with_media

            image_bytes = image_path.read_bytes()
            ext = image_path.suffix.lower()
            mime_map = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".webp": "image/webp",
                ".gif": "image/gif",
                ".bmp": "image/bmp",
            }
            mime_type = mime_map.get(ext, "image/jpeg")

            prompt = (
                "Extract all visible text from this image accurately, preserving line order "
                "and formatting. Return ONLY the extracted text with no commentary or markdown fences."
            )
            if language_hint and language_hint != "auto":
                prompt += f" The text is likely in language code '{language_hint}'."

            extracted = generate_with_media(
                prompt,
                data=image_bytes,
                mime_type=mime_type,
                model=settings.gemini_model,
                timeout=30.0,
            ).strip()
            word_count = len(extracted.split())
            return {
                "success": bool(extracted),
                "extracted_text": extracted,
                "confidence": 0.95 if word_count >= 5 else (0.85 if word_count > 0 else 0.0),
                "word_count": word_count,
                "language": language_hint or "auto",
                "engine_used": f"gemini:{settings.gemini_model}",
            }
        except Exception as exc:
            return {
                "success": False,
                "extracted_text": "",
                "confidence": 0.0,
                "word_count": 0,
                "language": language_hint or "auto",
                "engine_used": "gemini_error",
                "error": f"Gemini OCR failed: {type(exc).__name__}: {exc}",
            }

    def _ocr_with_tesseract(self, image_path: Path, language_hint: Optional[str] = None) -> dict:
        """Fallback local OCR using Tesseract when installed."""
        try:
            import pytesseract
            from PIL import Image

            img = Image.open(image_path)
            if img.mode != "RGB":
                img = img.convert("RGB")

            lang_map = {
                "en": "eng", "hi": "hin", "ta": "tam", "te": "tel",
                "kn": "kan", "bn": "ben", "ml": "mal", "mr": "mar",
                "gu": "guj", "pa": "pan", "es": "spa", "fr": "fra",
                "de": "deu", "ar": "ara", "zh": "chi_sim", "ja": "jpn",
            }
            tess_lang = "eng"
            if language_hint and language_hint != "auto":
                tess_lang = lang_map.get(language_hint.split("-")[0].lower(), "eng")

            text = pytesseract.image_to_string(img, lang=tess_lang).strip()
            word_count = len(text.split())
            return {
                "success": bool(text),
                "extracted_text": text,
                "confidence": 0.85 if text else 0.0,
                "word_count": word_count,
                "language": language_hint or "auto",
                "engine_used": "tesseract",
            }
        except ImportError:
            return {
                "success": False,
                "extracted_text": "",
                "confidence": 0.0,
                "word_count": 0,
                "language": language_hint or "auto",
                "engine_used": "none",
                "error": "No OCR engine succeeded (set GEMINI_API_KEY or install pytesseract).",
            }
        except Exception as exc:
            return {
                "success": False,
                "extracted_text": "",
                "confidence": 0.0,
                "word_count": 0,
                "language": language_hint or "auto",
                "engine_used": "tesseract",
                "error": f"Tesseract OCR failed: {exc}",
            }

    def extract_text_from_pdf(
        self,
        pdf_path: Path,
        language_hint: Optional[str] = None,
        engine: str = "gemini",
        max_pages: int = 50,
    ) -> dict:
        """Extract text from PDF via PyPDF2 first, falling back to Gemini inline PDF OCR for scanned PDFs."""
        page_results: List[dict] = []
        total_words = 0

        # 1. Fast native text extraction with PyPDF2 (works locally & on Vercel)
        try:
            from PyPDF2 import PdfReader

            reader = PdfReader(str(pdf_path))
            for i, page in enumerate(reader.pages[:max_pages]):
                txt = (page.extract_text() or "").strip()
                wc = len(txt.split())
                page_results.append(
                    {
                        "page_number": i + 1,
                        "text": txt,
                        "confidence": 0.99 if wc > 0 else 0.0,
                        "word_count": wc,
                    }
                )
                total_words += wc
        except Exception:
            page_results = []
            total_words = 0

        if total_words >= 3:
            total_text = "\n\n".join(p["text"] for p in page_results if p["text"])
            return {
                "success": True,
                "page_count": len(page_results),
                "page_texts": page_results,
                "total_text": total_text,
                "total_words": total_words,
                "avg_confidence": 0.99,
                "language": language_hint or "auto",
                "engine_used": "pypdf2",
            }

        # 2. Fallback for scanned/image-based PDFs: Gemini inline PDF OCR
        if settings.gemini_configured:
            try:
                from modules.module1_voice_ai.backend.gemini_client import generate_with_media

                pdf_bytes = pdf_path.read_bytes()
                prompt = (
                    "Extract all readable text from this PDF document preserving page order "
                    "and line breaks. Return ONLY the extracted text with no commentary."
                )
                if language_hint and language_hint != "auto":
                    prompt += f" The document is likely in language code '{language_hint}'."

                extracted = generate_with_media(
                    prompt,
                    data=pdf_bytes,
                    mime_type="application/pdf",
                    model=settings.gemini_model,
                    timeout=35.0,
                ).strip()
                wc = len(extracted.split())
                if extracted:
                    return {
                        "success": True,
                        "page_count": max(1, len(page_results)),
                        "page_texts": [
                            {
                                "page_number": 1,
                                "text": extracted,
                                "confidence": 0.93,
                                "word_count": wc,
                            }
                        ],
                        "total_text": extracted,
                        "total_words": wc,
                        "avg_confidence": 0.93,
                        "language": language_hint or "auto",
                        "engine_used": f"gemini:{settings.gemini_model}_pdf_ocr",
                    }
            except Exception as exc:
                return {
                    "success": False,
                    "error": f"PDF OCR failed: {type(exc).__name__}: {exc}",
                    "page_count": len(page_results),
                    "page_texts": [],
                }

        return {
            "success": False,
            "error": "No text could be extracted from PDF. Ensure it contains selectable text or configure GEMINI_API_KEY.",
            "page_count": len(page_results),
            "page_texts": [],
        }


# Global OCR service instance
ocr_service = OCRService()
