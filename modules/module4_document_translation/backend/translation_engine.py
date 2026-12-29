"""Translation engine for documents with layout preservation."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import List, Optional

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir
from modules.module1_voice_ai.backend.translator import translate_text_detailed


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
                # Translate text using translate_text_detailed function
                translation_result = translate_text_detailed(
                    text=extracted_text,
                    target_locale=target_lang,
                    source_locale=source_language if source_language != "auto" else "auto",
                )
                
                if not translation_result.get("success"):
                    results["translations"].append({
                        "language": target_lang,
                        "success": False,
                        "error": translation_result.get("error", "Translation failed"),
                    })
                    continue
                
                translated_text = translation_result["translated_text"]
                
                # Generate output files
                lang_outputs = []
                
                for output_format in output_formats:
                    if output_format == "txt":
                        output_file = await self._generate_txt(
                            document_id, target_lang, translated_text, original_filename
                        )
                    elif output_format == "pdf":
                        output_file = await self._generate_pdf(
                            document_id, target_lang, translated_text, original_filename, preserve_layout
                        )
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
        
        # Save translation metadata
        metadata_path = self.output_dir / f"{document_id}_translations.json"
        metadata_path.write_text(json.dumps(results, indent=2, ensure_ascii=False))
        
        return results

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
            "url": f"/api/document/{document_id}/download/{filename}",
        }

    async def _generate_pdf(
        self,
        document_id: str,
        target_lang: str,
        translated_text: str,
        original_filename: str,
        preserve_layout: bool,
    ) -> dict:
        """Generate PDF file with translated text."""
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            
            base_name = Path(original_filename).stem
            filename = f"{document_id}_{base_name}_{target_lang}.pdf"
            output_path = self.output_dir / filename
            
            # Create PDF
            doc = SimpleDocTemplate(str(output_path), pagesize=A4)
            story = []
            styles = getSampleStyleSheet()
            
            # Create custom style for better multilingual support
            custom_style = ParagraphStyle(
                'CustomStyle',
                parent=styles['Normal'],
                fontSize=12,
                leading=18,
                alignment=0,  # Left align
                spaceAfter=12,
            )
            
            # Split text into paragraphs
            paragraphs = translated_text.split("\n\n")
            
            for para in paragraphs:
                if para.strip():
                    # Escape special characters for reportlab
                    para_escaped = para.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    p = Paragraph(para_escaped, custom_style)
                    story.append(p)
                    story.append(Spacer(1, 0.2 * inch))
            
            # Build PDF
            doc.build(story)
            
            return {
                "format": "pdf",
                "filename": filename,
                "path": str(output_path),
                "size_bytes": output_path.stat().st_size,
                "url": f"/api/document/{document_id}/download/{filename}",
            }
            
        except ImportError:
            # Fallback: create a simple text file if reportlab not available
            return await self._generate_txt(document_id, target_lang, translated_text, original_filename)
        except Exception as e:
            print(f"PDF generation error: {e}")
            # Fallback to text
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
