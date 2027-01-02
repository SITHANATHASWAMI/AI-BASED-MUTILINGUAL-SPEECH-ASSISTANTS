"""FastAPI routes for Document Translation Service."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from modules.module4_document_translation.backend.document_processor import document_processor
from modules.module4_document_translation.backend.models import DocumentShareRequest, ShareResponse
from modules.module4_document_translation.backend.sharing_service import sharing_service
from modules.module4_document_translation.backend.translation_engine import translation_engine
from modules.module1_voice_ai.backend.config.settings import get_module_output_dir

router = APIRouter(prefix="/api/document", tags=["Document Translation"])


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    target_languages: str = Form(...),  # Comma-separated language codes
    source_language: str = Form("auto"),
    preserve_layout: bool = Form(True),
    ocr_engine: str = Form("gemini"),
    output_formats: str = Form("pdf,docx,txt"),
    customer_id: int = Form(1),
):
    """
    Upload and process a document or image for translation.
    
    Supported formats: JPG, PNG, WEBP, PDF, TXT, DOCX
    """
    # Validate file
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    # Read file data
    file_data = await file.read()
    if not file_data:
        raise HTTPException(status_code=400, detail="Empty file uploaded")
    
    # Parse target languages
    target_langs = [lang.strip() for lang in target_languages.split(",") if lang.strip()]
    if not target_langs:
        raise HTTPException(status_code=400, detail="At least one target language required")
    
    # Parse output formats
    formats = [fmt.strip().lower() for fmt in output_formats.split(",") if fmt.strip()]
    if not formats:
        formats = ["pdf", "txt"]
    
    try:
        file_ext = Path(file.filename).suffix.lower()
        is_image_upload = file_ext in {".jpg", ".jpeg", ".png", ".webp"}
        is_pptx_upload = file_ext == ".pptx"
        fast_photo_mode = is_image_upload and preserve_layout and any(
            fmt in {"pdf", "jpg", "jpeg", "pptx", "ppt"} for fmt in formats
        )
        fast_pptx_mode = is_pptx_upload and preserve_layout and any(
            fmt in {"pptx", "ppt"} for fmt in formats
        )

        # Single-pass in-place translation for .pptx uploads (keeps themes, shapes, tables & images!)
        pptx_layout_attempted_failed = False
        if fast_pptx_mode:
            import json as _json
            import uuid as _uuid
            document_id = f"doc_{_uuid.uuid4().hex[:12]}"
            safe_upload = document_processor.upload_dir / f"{document_id}_{Path(file.filename).name}"
            safe_upload.write_bytes(file_data)
            try:
                translation_result = await translation_engine.translate_document(
                    document_id=document_id,
                    extracted_text="",
                    source_language=source_language,
                    target_languages=target_langs,
                    output_formats=formats,
                    preserve_layout=True,
                    original_filename=file.filename,
                    source_file_path=str(safe_upload),
                )
            except Exception as _px_err:
                print(f"fast_pptx_mode error: {_px_err}")
                translation_result = {"translations": []}

            tr_list = translation_result.get("translations", [])
            if any(t.get("success") and t.get("layout_preserved") for t in tr_list):
                preview_txt = next((t.get("translated_text", "") for t in tr_list if t.get("success")), "")
                slide_cnt = next(
                    (f.get("slide_count", 1) for t in tr_list for f in (t.get("files") or []) if f.get("format") == "pptx"),
                    1,
                )
                meta_obj = {
                    "success": True,
                    "document_id": document_id,
                    "original_filename": file.filename,
                    "file_type": "pptx",
                    "file_size_bytes": len(file_data),
                    "file_path": str(safe_upload),
                    "source_language": source_language,
                    "ocr_confidence": 1.0,
                    "ocr_engine": "pptx_layout_translator",
                    "word_count": len(preview_txt.split()),
                    "page_count": slide_cnt,
                    "extracted_text": preview_txt,
                }
                try:
                    (document_processor.upload_dir / f"{document_id}_metadata.json").write_text(
                        _json.dumps(meta_obj, indent=2, ensure_ascii=False),
                        encoding="utf-8",
                    )
                except Exception:
                    pass
                return {
                    "success": True,
                    "error": None,
                    "document_id": document_id,
                    "original_filename": file.filename,
                    "file_type": "pptx",
                    "file_size_bytes": len(file_data),
                    "source_language": source_language,
                    "detected_language": source_language,
                    "ocr_confidence": 1.0,
                    "word_count": len(preview_txt.split()),
                    "page_count": slide_cnt,
                    "extracted_preview": preview_txt[:4000],
                    "translations": tr_list,
                    "status": "completed",
                }
            pptx_layout_attempted_failed = True
            try:
                safe_upload.unlink(missing_ok=True)
            except Exception:
                pass

        # Single-pass Vision optimization for photos: save directly and let image_layout_translator
        # detect boxes + translate in ONE Gemini Vision call (2x faster, avoids duplicate OCR 429s!).
        photo_layout_attempted_failed = False
        if fast_photo_mode:
            import json as _json
            import uuid as _uuid
            document_id = f"doc_{_uuid.uuid4().hex[:12]}"
            safe_upload = document_processor.upload_dir / f"{document_id}_{Path(file.filename).name}"
            safe_upload.write_bytes(file_data)
            try:
                translation_result = await translation_engine.translate_document(
                    document_id=document_id,
                    extracted_text="",
                    source_language=source_language,
                    target_languages=target_langs,
                    output_formats=formats,
                    preserve_layout=True,
                    original_filename=file.filename,
                    source_file_path=str(safe_upload),
                )
            except Exception as _fp_err:
                print(f"fast_photo_mode error: {_fp_err}")
                translation_result = {"translations": []}

            tr_list = translation_result.get("translations", [])
            if any(t.get("success") and t.get("layout_preserved") for t in tr_list):
                preview_txt = next((t.get("translated_text", "") for t in tr_list if t.get("success")), "")
                meta_obj = {
                    "success": True,
                    "document_id": document_id,
                    "original_filename": file.filename,
                    "file_type": file_ext.lstrip("."),
                    "file_size_bytes": len(file_data),
                    "file_path": str(safe_upload),
                    "source_language": source_language,
                    "ocr_confidence": 0.96,
                    "ocr_engine": "gemini-vision-layout",
                    "word_count": len(preview_txt.split()),
                    "page_count": 1,
                    "extracted_text": preview_txt,
                }
                try:
                    (document_processor.upload_dir / f"{document_id}_metadata.json").write_text(
                        _json.dumps(meta_obj, indent=2, ensure_ascii=False),
                        encoding="utf-8",
                    )
                except Exception:
                    pass
                return {
                    "success": True,
                    "error": None,
                    "document_id": document_id,
                    "original_filename": file.filename,
                    "file_type": file_ext.lstrip("."),
                    "file_size_bytes": len(file_data),
                    "source_language": source_language,
                    "detected_language": source_language,
                    "ocr_confidence": 0.96,
                    "word_count": len(preview_txt.split()),
                    "page_count": 1,
                    "extracted_preview": preview_txt[:4000],
                    "translations": tr_list,
                    "status": "completed",
                }
            # Avoid retrying image_layout_translator a 3rd time on the fallback path
            photo_layout_attempted_failed = True
            try:
                safe_upload.unlink(missing_ok=True)
            except Exception:
                pass

        # Step 1: Process document (OCR if needed)
        process_result = await document_processor.process_upload(
            file_data=file_data,
            filename=file.filename,
            source_language=source_language,
            ocr_engine=ocr_engine,
        )
        
        if not process_result.get("success"):
            return {
                "success": False,
                "error": process_result.get("error", "Document processing failed"),
                "document_id": process_result.get("document_id"),
            }
        
        document_id = process_result["document_id"]
        extracted_text = process_result.get("extracted_text", "")
        
        if not extracted_text or len(extracted_text.strip()) < 10:
            return {
                "success": False,
                "error": "No text could be extracted from the document. Please ensure the image is clear and contains readable text.",
                "document_id": document_id,
                "ocr_confidence": process_result.get("ocr_confidence", 0.0),
            }
        
        # Step 2: Translate document (pass source file path so PDFs preserve table lines, borders & logos!)
        translation_result = await translation_engine.translate_document(
            document_id=document_id,
            extracted_text=extracted_text,
            source_language=source_language,
            target_languages=target_langs,
            output_formats=formats,
            preserve_layout=False if (photo_layout_attempted_failed or pptx_layout_attempted_failed) else preserve_layout,
            original_filename=file.filename,
            source_file_path=process_result.get("file_path"),
        )
        
        translations_list = translation_result.get("translations", [])
        if pptx_layout_attempted_failed:
            for _tr in translations_list:
                if _tr.get("success") and not _tr.get("layout_warning"):
                    _tr["layout_warning"] = (
                        "In-place PPTX translation could not update slides directly; "
                        "built a clean translated presentation deck instead."
                    )
        if photo_layout_attempted_failed:
            for _tr in translations_list:
                if _tr.get("success") and not _tr.get("layout_warning"):
                    _tr["layout_warning"] = (
                        "In-place photo layout overlay could not isolate text regions on this image; "
                        "delivered clean OCR + HarfBuzz text translation instead."
                    )
        any_ok = any(t.get("success") for t in translations_list)
        first_err = next((t.get("error") for t in translations_list if not t.get("success")), None)
        # Combine results (never report success=True when all translations failed)
        return {
            "success": any_ok,
            "error": None if any_ok else (first_err or "Translation failed"),
            "document_id": document_id,
            "original_filename": file.filename,
            "file_type": process_result.get("file_type"),
            "file_size_bytes": process_result.get("file_size_bytes"),
            "source_language": source_language,
            "detected_language": process_result.get("source_language"),
            "ocr_confidence": process_result.get("ocr_confidence", 1.0),
            "word_count": process_result.get("word_count", 0),
            "page_count": process_result.get("page_count", 1),
            "extracted_preview": extracted_text[:4000],
            "translations": translations_list,
            "status": "completed" if any_ok else "failed",
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Document processing error: {str(e)}")


@router.get("/{document_id}/status")
def get_document_status(document_id: str):
    """Get document processing status."""
    metadata = document_processor.get_document_metadata(document_id)
    
    if not metadata:
        raise HTTPException(status_code=404, detail="Document not found")
    
    translation_result = translation_engine.get_translation_result(document_id)
    
    return {
        "document_id": document_id,
        "status": "completed" if translation_result else "processing",
        "metadata": metadata,
        "translations": translation_result.get("translations", []) if translation_result else [],
    }


@router.get("/{document_id}/result")
def get_translation_result(document_id: str):
    """Get complete translation result with download links."""
    metadata = document_processor.get_document_metadata(document_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="Document not found")
    
    translation_result = translation_engine.get_translation_result(document_id)
    if not translation_result:
        raise HTTPException(status_code=404, detail="Translation not found")
    
    return {
        "document_id": document_id,
        "status": "completed",
        "metadata": metadata,
        "translations": translation_result.get("translations", []),
    }


@router.get("/{document_id}/download/{filename}")
def download_translated_file(document_id: str, filename: str):
    """Download a translated document file."""
    output_dir = get_module_output_dir("module4_document_translation") / "translated"
    file_path = output_dir / filename
    
    # Security: Verify document_id matches filename
    if not filename.startswith(document_id):
        raise HTTPException(status_code=403, detail="Invalid document ID for this file")
    
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    
    # Determine media type
    ext = Path(filename).suffix.lower()
    media_types = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".ppt": "application/vnd.ms-powerpoint",
        ".txt": "text/plain",
        ".png": "image/png",
        ".jpg": "image/jpeg",
    }
    media_type = media_types.get(ext, "application/octet-stream")
    
    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=filename,
    )


@router.post("/{document_id}/share")
def share_document(document_id: str, request: DocumentShareRequest, http_request: Request):
    """
    Share translated document via email, WhatsApp, link, or QR code.
    """
    # Verify document exists
    translation_result = translation_engine.get_translation_result(document_id)
    if not translation_result:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Collect file paths
    file_paths = []
    for trans in translation_result.get("translations", []):
        if trans.get("success") and trans.get("files"):
            file_paths.extend([f["path"] for f in trans["files"]])
    
    # Create share using active request origin so links work on both localhost and Vercel
    origin = str(http_request.base_url).rstrip("/")
    share_result = sharing_service.create_share(
        document_id=document_id,
        method=request.method,
        recipient=request.recipient,
        expires_in_hours=request.expires_in_hours,
        language_code=request.language_code,
        include_original=request.include_original,
        file_paths=file_paths,
        base_url_override=origin,
    )
    
    if not share_result.get("success"):
        raise HTTPException(status_code=500, detail="Failed to create share")
    
    return share_result


@router.get("/shared/{share_code}")
def access_shared_document(share_code: str):
    """
    Access a shared document via public share code.
    """
    share_info = sharing_service.get_share_info(share_code, increment_access=True)
    
    if not share_info:
        raise HTTPException(status_code=404, detail="Share link not found")
    
    if share_info.get("status") == "expired":
        raise HTTPException(status_code=410, detail="Share link has expired")
    
    if share_info.get("status") == "revoked":
        raise HTTPException(status_code=403, detail="Share link has been revoked")
    
    # Get document details
    document_id = share_info["document_id"]
    translation_result = translation_engine.get_translation_result(document_id)
    
    if not translation_result:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return {
        "share_code": share_code,
        "document_id": document_id,
        "translations": translation_result.get("translations", []),
        "expires_at": share_info.get("expires_at"),
        "access_count": share_info.get("access_count", 0),
    }


@router.get("/qr/{qr_filename}")
def get_qr_code(qr_filename: str):
    """Get QR code image for sharing."""
    qr_dir = get_module_output_dir("module4_document_translation") / "shares" / "qr_codes"
    qr_path = qr_dir / qr_filename
    
    if not qr_path.exists() or not qr_path.is_file():
        raise HTTPException(status_code=404, detail="QR code not found")
    
    return FileResponse(
        path=str(qr_path),
        media_type="image/png",
        filename=qr_filename,
    )


@router.delete("/shared/{share_code}")
def revoke_share(share_code: str):
    """Revoke a share link."""
    success = sharing_service.revoke_share(share_code)
    
    if not success:
        raise HTTPException(status_code=404, detail="Share link not found")
    
    return {"success": True, "message": "Share link revoked"}


@router.get("/formats")
def get_supported_formats():
    """Get list of supported file formats and languages."""
    return {
        "supported_input_formats": {
            "images": ["jpg", "jpeg", "png", "webp", "gif", "bmp"],
            "documents": ["pdf", "pptx", "txt", "docx"],
        },
        "supported_output_formats": ["pdf", "jpg", "pptx", "docx", "txt"],
        "ocr_engines": ["gemini", "tesseract"],
        "max_file_size_mb": 10,
        "max_pages": 50,
    }
