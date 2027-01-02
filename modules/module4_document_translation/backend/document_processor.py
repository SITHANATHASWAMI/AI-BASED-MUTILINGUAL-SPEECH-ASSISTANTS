"""Document processing for various file formats."""

from __future__ import annotations

import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir
from modules.module4_document_translation.backend.ocr_service import ocr_service


class DocumentProcessor:
    """Process and prepare documents for translation."""

    def __init__(self):
        self.upload_dir = get_module_output_dir("module4_document_translation") / "uploads"
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        
        self.supported_image_formats = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
        self.supported_doc_formats = {".pdf", ".txt", ".docx", ".doc", ".pptx", ".ppt"}

    async def process_upload(
        self,
        file_data: bytes,
        filename: str,
        source_language: str = "auto",
        ocr_engine: str = "gemini"
    ) -> dict:
        """
        Process uploaded document/image.
        
        Returns:
            dict with document_id, file_type, extracted_text, metadata
        """
        document_id = f"doc_{uuid.uuid4().hex[:12]}"
        file_ext = Path(filename).suffix.lower()
        
        # Save uploaded file
        saved_path = self.upload_dir / f"{document_id}_{filename}"
        saved_path.write_bytes(file_data)
        
        # Determine file type and process
        if file_ext in self.supported_image_formats:
            result = self._process_image(saved_path, source_language, ocr_engine)
        elif file_ext == ".pdf":
            result = self._process_pdf(saved_path, source_language, ocr_engine)
        elif file_ext == ".txt":
            result = self._process_text(saved_path)
        elif file_ext == ".docx":
            result = self._process_docx(saved_path, source_language)
        elif file_ext == ".doc":
            return {
                "success": False,
                "error": (
                    "Legacy binary .doc (Word 97–2003) is not supported directly on serverless cloud. "
                    "Please open it in Word / Google Docs, save as .docx, and upload again."
                ),
                "supported_formats": sorted(self.supported_image_formats | self.supported_doc_formats),
            }
        elif file_ext == ".pptx":
            result = self._process_pptx(saved_path, source_language)
        elif file_ext == ".ppt":
            return {
                "success": False,
                "error": (
                    "Legacy binary .ppt (PowerPoint 97–2003) is not supported directly on serverless cloud. "
                    "Please open it in PowerPoint / Google Slides, save as .pptx, and upload again."
                ),
                "supported_formats": sorted(self.supported_image_formats | self.supported_doc_formats),
            }
        else:
            return {
                "success": False,
                "error": f"Unsupported file format: {file_ext}",
                "supported_formats": list(self.supported_image_formats | self.supported_doc_formats),
            }
        
        # Add common metadata
        result["document_id"] = document_id
        result["original_filename"] = filename
        result["file_path"] = str(saved_path)
        result["file_size_bytes"] = len(file_data)
        result["file_type"] = file_ext.lstrip(".")
        result["created_at"] = datetime.now(timezone.utc).isoformat()
        
        # Save metadata
        metadata_path = self.upload_dir / f"{document_id}_metadata.json"
        metadata_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))
        
        return result

    def _process_image(self, image_path: Path, language_hint: str, engine: str) -> dict:
        """Process image file with OCR."""
        ocr_result = ocr_service.extract_text_from_image(
            image_path=image_path,
            language_hint=language_hint if language_hint != "auto" else None,
            engine=engine
        )
        
        # Get image dimensions
        try:
            img = Image.open(image_path)
            width, height = img.size
        except Exception:
            width, height = 0, 0
        
        return {
            "success": ocr_result.get("success", False),
            "extracted_text": ocr_result.get("extracted_text", ""),
            "ocr_confidence": ocr_result.get("confidence", 0.0),
            "word_count": ocr_result.get("word_count", 0),
            "page_count": 1,
            "source_language": language_hint,
            "engine_used": ocr_result.get("engine_used", engine),
            "image_width": width,
            "image_height": height,
        }

    def _process_pdf(self, pdf_path: Path, language_hint: str, engine: str) -> dict:
        """Process PDF file with OCR."""
        ocr_result = ocr_service.extract_text_from_pdf(
            pdf_path=pdf_path,
            language_hint=language_hint if language_hint != "auto" else None,
            engine=engine,
            max_pages=50
        )
        
        return {
            "success": ocr_result.get("success", False),
            "extracted_text": ocr_result.get("total_text", ""),
            "ocr_confidence": ocr_result.get("avg_confidence", 0.0),
            "word_count": ocr_result.get("total_words", 0),
            "page_count": ocr_result.get("page_count", 0),
            "page_texts": ocr_result.get("page_texts", []),
            "source_language": language_hint,
            "engine_used": ocr_result.get("engine_used", engine),
        }

    def _process_text(self, text_path: Path) -> dict:
        """Process plain text file (UTF-8, UTF-8 BOM, Windows-1252, Latin-1)."""
        try:
            raw = text_path.read_bytes()
            text_content = None
            for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
                try:
                    text_content = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            if text_content is None:
                text_content = raw.decode("utf-8", errors="replace")
            word_count = len(text_content.split())
            
            return {
                "success": True,
                "extracted_text": text_content,
                "ocr_confidence": 1.0,  # No OCR needed
                "word_count": word_count,
                "page_count": 1,
                "source_language": "auto",
                "engine_used": "none",
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "extracted_text": "",
            }

    def _process_docx(self, docx_path: Path, language_hint: str) -> dict:
        """Process DOCX file (paragraphs and tables in document order)."""
        try:
            from docx import Document
            from docx.table import Table
            from docx.text.paragraph import Paragraph
            
            doc = Document(docx_path)
            blocks: List[str] = []
            paragraph_count = 0
            table_count = 0

            for child in doc.element.body.iterchildren():
                tag = child.tag.rsplit("}", 1)[-1]
                if tag == "p":
                    txt = Paragraph(child, doc).text.strip()
                    if txt:
                        blocks.append(txt)
                        paragraph_count += 1
                elif tag == "tbl":
                    table_count += 1
                    tbl = Table(child, doc)
                    for row in tbl.rows:
                        cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
                        if cells:
                            blocks.append(" | ".join(cells))

            extracted_text = "\n\n".join(blocks)
            word_count = len(extracted_text.split())
            
            return {
                "success": True,
                "extracted_text": extracted_text,
                "ocr_confidence": 1.0,  # No OCR needed
                "word_count": word_count,
                "page_count": max(1, len(doc.sections)),
                "paragraph_count": paragraph_count,
                "table_count": table_count,
                "source_language": language_hint,
                "engine_used": "docx_parser",
            }
        except ImportError:
            return {
                "success": False,
                "error": "python-docx not installed. Install with: pip install python-docx",
                "extracted_text": "",
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "extracted_text": "",
            }

    def _process_pptx(self, pptx_path: Path, language_hint: str) -> dict:
        """Process PPTX presentation file (shapes, groups, tables)."""
        try:
            from modules.module4_document_translation.backend.pptx_layout_translator import (
                extract_pptx_text_by_slide,
            )

            info = extract_pptx_text_by_slide(pptx_path)
            return {
                "success": True,
                "extracted_text": info.get("extracted_text", ""),
                "ocr_confidence": 1.0,
                "word_count": info.get("word_count", 0),
                "page_count": info.get("slide_count", 1),
                "slide_texts": info.get("slide_texts", []),
                "source_language": language_hint,
                "engine_used": "pptx_parser",
            }
        except ImportError:
            return {
                "success": False,
                "error": "python-pptx not installed. Install with: pip install python-pptx",
                "extracted_text": "",
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "extracted_text": "",
            }

    def get_document_metadata(self, document_id: str) -> Optional[dict]:
        """Retrieve document metadata."""
        metadata_path = self.upload_dir / f"{document_id}_metadata.json"
        if not metadata_path.exists():
            return None
        
        try:
            return json.loads(metadata_path.read_text(encoding="utf-8"))
        except Exception:
            return None


# Global document processor instance
document_processor = DocumentProcessor()
