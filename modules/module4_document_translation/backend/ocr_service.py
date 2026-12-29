"""OCR service using Gemini Vision API and Tesseract as fallback."""

from __future__ import annotations

import base64
import io
import os
import uuid
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image

from modules.module1_voice_ai.backend.config.settings import settings, get_module_output_dir


class OCRService:
    """Optical Character Recognition service with multiple engines."""

    def __init__(self):
        self.output_dir = get_module_output_dir("module4_document_translation") / "ocr_cache"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.gemini_available = settings.gemini_configured

    def extract_text_from_image(
        self,
        image_path: Path,
        language_hint: Optional[str] = None,
        engine: str = "gemini"
    ) -> dict:
        """Extract text from an image using OCR.
        
        Args:
            image_path: Path to image file
            language_hint: Optional language hint for better accuracy
            engine: OCR engine ("gemini" or "tesseract")
            
        Returns:
            dict with status, text, confidence, and metadata
        """
        ocr_id = str(uuid.uuid4())[:8]
        
        # For Vercel serverless - only Gemini is available (no Tesseract binary)
        if not self.gemini_available:
            return {
                "status": "error",
                "text": "",
                "confidence": 0.0,
                "engine": "none",
                "error": "OCR not available on serverless deployment. Gemini API key required.",
                "ocr_id": ocr_id
            }
        
        # Try Gemini Vision API
        if engine == "gemini" or engine == "auto":
            try:
                result = self._extract_with_gemini(image_path, language_hint)
                result["ocr_id"] = ocr_id
                return result
            except Exception as e:
                # Fallback to Tesseract only on local/full installations
                try:
                    import pytesseract
                    result = self._extract_with_tesseract(image_path, language_hint)
                    result["ocr_id"] = ocr_id
                    return result
                except (ImportError, Exception):
                    return {
                        "status": "error",
                        "text": "",
                        "confidence": 0.0,
                        "engine": "none",
                        "error": f"Gemini OCR failed: {str(e)}. Tesseract not available.",
                        "ocr_id": ocr_id
                    }
        
        # Tesseract requested but not available on serverless
        return {
            "status": "error",
            "text": "",
            "confidence": 0.0,
            "engine": "none",
            "error": "Tesseract OCR not available on serverless. Use Gemini engine.",
            "ocr_id": ocr_id
        }
        """
        Extract text from an image using OCR.
        
        Args:
            image_path: Path to the image file
            language_hint: Optional language hint for better accuracy
            engine: OCR engine to use ('gemini' or 'tesseract')
            
        Returns:
            dict with extracted_text, confidence, language, word_count, engine_used
        """
        if engine == "gemini" and self.gemini_available:
            return self._ocr_with_gemini(image_path, language_hint)
        else:
            return self._ocr_with_tesseract(image_path, language_hint)

    def _ocr_with_gemini(self, image_path: Path, language_hint: Optional[str] = None) -> dict:
        """Extract text using Gemini Vision API."""
        try:
            from modules.module1_voice_ai.backend.gemini_client import gemini_client
            
            # Read and encode image
            with open(image_path, "rb") as f:
                image_data = f.read()
            
            # Determine MIME type
            ext = image_path.suffix.lower()
            mime_map = {
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".png": "image/png",
                ".webp": "image/webp",
                ".gif": "image/gif",
            }
            mime_type = mime_map.get(ext, "image/jpeg")
            
            # Build prompt
            prompt = "Extract all text from this image. Return the text exactly as it appears, maintaining the original layout and structure. Include all visible text, even if partially visible or at an angle."
            
            if language_hint and language_hint != "auto":
                prompt += f"\n\nNote: The text is likely in {language_hint} language."
            
            # Call Gemini Vision
            response = gemini_client.generate_with_image(
                prompt=prompt,
                image_data=image_data,
                mime_type=mime_type,
            )
            
            if response.get("success") and response.get("text"):
                extracted_text = response["text"].strip()
                word_count = len(extracted_text.split())
                
                # Estimate confidence based on response quality
                confidence = 0.95 if word_count > 10 else 0.85
                
                return {
                    "success": True,
                    "extracted_text": extracted_text,
                    "confidence": confidence,
                    "word_count": word_count,
                    "language": language_hint or "auto",
                    "engine_used": "gemini_vision",
                    "model": response.get("model", "gemini-1.5-flash"),
                }
            else:
                # Fallback to Tesseract
                return self._ocr_with_tesseract(image_path, language_hint)
                
        except Exception as e:
            print(f"Gemini OCR error: {e}")
            # Fallback to Tesseract
            return self._ocr_with_tesseract(image_path, language_hint)

    def _ocr_with_tesseract(self, image_path: Path, language_hint: Optional[str] = None) -> dict:
        """Extract text using Tesseract OCR (not available on Vercel serverless)."""
        try:
            import pytesseract
            from PIL import Image
            
            # Open and preprocess image
            img = Image.open(image_path)
            
            # Convert to RGB if necessary
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Map language hint to Tesseract language codes
            lang_code = "eng"  # default to English
            if language_hint:
                # You can expand this mapping for more languages
                lang_map = {
                    "hi": "hin",  # Hindi
                    "te": "tel",  # Telugu
                    "ta": "tam",  # Tamil
                    "es": "spa",  # Spanish
                    "fr": "fra",  # French
                    "de": "deu",  # German
                }
                lang_code = lang_map.get(language_hint, "eng")
            
            # Perform OCR
            text = pytesseract.image_to_string(img, lang=lang_code)
            confidence_data = pytesseract.image_to_data(img, lang=lang_code, output_type=pytesseract.Output.DICT)
            
            # Calculate average confidence
            confidences = [float(c) for c in confidence_data['conf'] if c != '-1']
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            
            extracted_text = text.strip()
            word_count = len(extracted_text.split())
            
            return {
                "success": True,
                "extracted_text": extracted_text,
                "confidence": avg_confidence / 100.0,  # Convert to 0-1 scale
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
                "error": "Tesseract not available. Install pytesseract for local OCR or use Gemini Vision API.",
            }
        except Exception as e:
            return {
                "success": False,
                "extracted_text": "",
                "confidence": 0.0,
                "word_count": 0,
                "language": language_hint or "auto",
                "engine_used": "tesseract",
                "error": f"Tesseract OCR failed: {str(e)}",
            }
            
            # Open image
            img = Image.open(image_path)
            
            # Map language codes to Tesseract language codes
            lang_map = {
                "en": "eng",
                "hi": "hin",
                "ta": "tam",
                "te": "tel",
                "ml": "mal",
                "kn": "kan",
                "bn": "ben",
                "gu": "guj",
                "pa": "pan",
                "mr": "mar",
                "es": "spa",
                "fr": "fra",
                "de": "deu",
                "ar": "ara",
                "zh": "chi_sim",
                "ja": "jpn",
                "ko": "kor",
            }
            
            tess_lang = "eng"  # Default
            if language_hint and language_hint != "auto":
                short_code = language_hint.split("-")[0].lower()
                tess_lang = lang_map.get(short_code, "eng")
            
            # Extract text with confidence
            data = pytesseract.image_to_data(img, lang=tess_lang, output_type=pytesseract.Output.DICT)
            
            # Filter out low confidence results
            extracted_words = []
            confidences = []
            
            for i, conf in enumerate(data["conf"]):
                if conf > 30:  # Confidence threshold
                    text = data["text"][i].strip()
                    if text:
                        extracted_words.append(text)
                        confidences.append(float(conf))
            
            extracted_text = " ".join(extracted_words)
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            
            return {
                "success": bool(extracted_text),
                "extracted_text": extracted_text,
                "confidence": avg_confidence / 100.0,  # Normalize to 0-1
                "word_count": len(extracted_words),
                "language": language_hint or "auto",
                "engine_used": "tesseract",
                "tesseract_version": pytesseract.get_tesseract_version(),
            }
            
        except ImportError:
            return {
                "success": False,
                "extracted_text": "",
                "confidence": 0.0,
                "word_count": 0,
                "language": language_hint or "auto",
                "engine_used": "none",
                "error": "Tesseract not installed. Please install pytesseract and tesseract-ocr.",
            }
        except Exception as e:
            return {
                "success": False,
                "extracted_text": "",
                "confidence": 0.0,
                "word_count": 0,
                "language": language_hint or "auto",
                "engine_used": "tesseract",
                "error": str(e),
            }

    def extract_text_from_pdf(
        self,
        pdf_path: Path,
        language_hint: Optional[str] = None,
        engine: str = "gemini",
        max_pages: int = 50
    ) -> dict:
        """
        Extract text from PDF by converting pages to images and running OCR.
        
        Args:
            pdf_path: Path to PDF file
            language_hint: Optional language hint
            engine: OCR engine to use
            max_pages: Maximum pages to process
            
        Returns:
            dict with page_texts (list), total_confidence, total_words, etc.
        """
        try:
            from pdf2image import convert_from_path
            
            # Convert PDF to images
            images = convert_from_path(pdf_path, dpi=300, fmt="png")
            
            page_results = []
            total_words = 0
            total_confidence = 0.0
            
            for i, img in enumerate(images[:max_pages]):
                # Save temporary image
                temp_img_path = self.output_dir / f"pdf_page_{uuid.uuid4().hex[:8]}_{i+1}.png"
                img.save(temp_img_path, "PNG")
                
                # Extract text from page
                result = self.extract_text_from_image(temp_img_path, language_hint, engine)
                
                page_results.append({
                    "page_number": i + 1,
                    "text": result.get("extracted_text", ""),
                    "confidence": result.get("confidence", 0.0),
                    "word_count": result.get("word_count", 0),
                })
                
                total_words += result.get("word_count", 0)
                total_confidence += result.get("confidence", 0.0)
                
                # Clean up temp image
                try:
                    temp_img_path.unlink()
                except Exception:
                    pass
            
            avg_confidence = total_confidence / len(page_results) if page_results else 0.0
            
            return {
                "success": True,
                "page_count": len(page_results),
                "page_texts": page_results,
                "total_text": "\n\n".join([p["text"] for p in page_results]),
                "total_words": total_words,
                "avg_confidence": avg_confidence,
                "language": language_hint or "auto",
                "engine_used": engine,
            }
            
        except ImportError:
            return {
                "success": False,
                "error": "pdf2image not installed. Install with: pip install pdf2image",
                "page_count": 0,
                "page_texts": [],
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "page_count": 0,
                "page_texts": [],
            }


# Global OCR service instance
ocr_service = OCRService()
