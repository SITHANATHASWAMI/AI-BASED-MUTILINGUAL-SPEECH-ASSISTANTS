"""Data models for document translation service."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class DocumentUploadRequest(BaseModel):
    """Request model for document upload."""
    target_languages: List[str] = Field(..., min_length=1, description="Target language codes")
    source_language: str = Field(default="auto", description="Source language (auto-detect if 'auto')")
    preserve_layout: bool = Field(default=True, description="Preserve original document layout")
    ocr_engine: str = Field(default="gemini", description="OCR engine: 'gemini' or 'tesseract'")
    output_formats: List[str] = Field(default=["pdf", "docx"], description="Output formats")
    customer_id: int = Field(default=1, description="Customer ID")


class TranslationStatus(BaseModel):
    """Translation job status."""
    document_id: str
    status: str = Field(..., description="pending, processing, completed, failed")
    progress: float = Field(default=0.0, ge=0, le=100)
    source_language: Optional[str] = None
    detected_text_length: Optional[int] = None
    ocr_confidence: Optional[float] = None
    target_languages: List[str] = []
    completed_languages: List[str] = []
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DocumentShareRequest(BaseModel):
    """Request model for sharing documents."""
    method: str = Field(..., pattern="^(email|whatsapp|link|qr)$")
    recipient: Optional[str] = Field(default=None, description="Email or phone for email/whatsapp")
    expires_in_hours: int = Field(default=72, ge=1, le=720, description="Link expiry time")
    language_code: str = Field(default="en-IN", description="Language for share message")
    include_original: bool = Field(default=False, description="Include original document")


class ShareResponse(BaseModel):
    """Response model for share operation."""
    success: bool
    share_code: str
    share_url: str
    qr_code_url: Optional[str] = None
    method: str
    expires_at: datetime
    message: str


class DocumentMetadata(BaseModel):
    """Document metadata."""
    document_id: str
    customer_id: int
    original_filename: str
    file_type: str
    file_size_bytes: int
    source_language: str
    target_languages: List[str]
    ocr_confidence: float
    page_count: int
    word_count: int
    created_at: datetime
    status: str


class TranslationResult(BaseModel):
    """Translation result with download links."""
    document_id: str
    status: str
    source_language: str
    translations: List[dict]  # {language, format, url, size_bytes}
    share_code: Optional[str] = None
    metadata: DocumentMetadata
