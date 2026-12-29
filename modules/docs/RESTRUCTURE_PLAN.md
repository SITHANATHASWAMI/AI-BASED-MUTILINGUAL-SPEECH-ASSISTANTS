# Project Restructure Plan

## Overview
Restructuring VoxTel Global from monolithic modules to microservices architecture with new document/photo translation feature.

## Current Structure Problems
- All modules bundled in single `api/main.py`
- Module dependencies are tightly coupled
- Hard to scale individual features
- No separation of concerns for new features

## New Architecture

### Microservices Structure
```
modules/
├── module1_voice_ai/           # Voice Processing Service
│   ├── service.py              # FastAPI microservice entry
│   ├── routes.py               # Voice-specific routes
│   └── [existing files...]
│
├── module2_database_auth/      # Auth & Database Service
│   ├── service.py              # FastAPI microservice entry
│   ├── routes.py               # Auth routes
│   └── [existing files...]
│
├── module3_emergency_handover/ # Emergency Service
│   ├── service.py              # FastAPI microservice entry
│   ├── routes.py               # Emergency routes
│   └── [existing files...]
│
└── module4_document_translation/  # 🆕 NEW: Document Translation Service
    ├── __init__.py
    ├── service.py              # FastAPI microservice entry
    ├── routes.py               # Document translation routes
    ├── ocr_service.py          # OCR processing (Tesseract/Gemini Vision)
    ├── document_processor.py   # PDF, Images, DOCX handling
    ├── translation_engine.py   # Translation with layout preservation
    ├── sharing_service.py      # Share via email, WhatsApp, download
    ├── models.py               # Document translation models
    └── output/                 # Translated documents storage
```

## New Feature: Document Translation (Module 4)

### Capabilities
1. **Upload & OCR**
   - Images: JPG, PNG, WEBP (Gemini Vision API or Tesseract)
   - Documents: PDF, DOCX, TXT
   - Multi-page support
   - Handwriting recognition (Gemini Vision)

2. **Translation with Layout**
   - Preserve original formatting
   - Translate text while keeping design
   - Support for tables, columns, headers

3. **Sharing Options**
   - Direct download (PDF/DOCX/Image)
   - Email delivery
   - WhatsApp sharing link
   - QR code generation for mobile
   - Shareable public link with expiry

4. **Language Support**
   - All 7,923 languages from world_languages catalog
   - Automatic language detection from document
   - Batch translation (multiple target languages)

### Technology Stack
- **OCR**: Google Gemini Vision API (primary), Tesseract OCR (fallback)
- **PDF Processing**: PyPDF2, pdf2image
- **Image Processing**: Pillow, OpenCV
- **Document Generation**: python-docx, reportlab
- **QR Codes**: qrcode library
- **File Storage**: Local + optional cloud (S3/GCS)

## Migration Strategy

### Phase 1: Module Separation (Day 1)
1. Create microservice structure for existing modules
2. Split routes into module-specific files
3. Update main.py to orchestrate microservices
4. Test all existing features

### Phase 2: Document Translation Feature (Day 2-3)
1. Create module4_document_translation
2. Implement OCR service with Gemini Vision
3. Build document processor for PDF/images
4. Add translation with layout preservation
5. Create sharing service with multiple options

### Phase 3: Integration & Testing (Day 4)
1. Integrate with existing auth system
2. Add document translation UI components
3. Test all sharing methods
4. Performance optimization

### Phase 4: Deployment (Day 5)
1. Update GitHub repository
2. Update documentation
3. Deploy to Vercel with new features
4. Create feature demo video

## Implementation Details

### New Dependencies
```
# requirements.txt additions
pytesseract>=0.3.10        # OCR fallback
pdf2image>=1.17.0          # PDF to image conversion
PyPDF2>=3.0.0              # PDF manipulation
python-docx>=1.1.0         # DOCX generation
reportlab>=4.0.0           # PDF generation
Pillow>=10.0.0             # Image processing
opencv-python>=4.8.0       # Advanced image processing
qrcode[pil]>=7.4.2         # QR code generation
```

### API Endpoints (Module 4)

#### Document Upload & Translation
```
POST /api/document/upload
- Multipart form: file, target_language, options
- Returns: document_id, preview_url, translation_job_id

GET /api/document/{document_id}/status
- Returns: processing status, progress percentage

GET /api/document/{document_id}/result
- Returns: translated document metadata, download links
```

#### Sharing
```
POST /api/document/{document_id}/share
- Body: method (email/whatsapp/link), recipients
- Returns: share_url, qr_code, tracking_id

GET /api/document/shared/{share_code}
- Public endpoint for accessing shared documents
- Returns: document preview and download link
```

### Database Schema (Module 2 extension)
```sql
CREATE TABLE document_translations (
    id INT PRIMARY KEY AUTO_INCREMENT,
    customer_id INT NOT NULL,
    original_filename VARCHAR(255),
    file_type VARCHAR(50),
    file_size_bytes INT,
    source_language VARCHAR(24),
    target_languages JSON,  -- Array of target language codes
    ocr_confidence FLOAT,
    ocr_text TEXT,
    translation_status ENUM('pending', 'processing', 'completed', 'failed'),
    output_files JSON,  -- Array of {lang, url, format}
    share_code VARCHAR(64) UNIQUE,
    share_expiry DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE document_shares (
    id INT PRIMARY KEY AUTO_INCREMENT,
    document_id INT NOT NULL,
    share_code VARCHAR(64) UNIQUE NOT NULL,
    share_method ENUM('email', 'whatsapp', 'link', 'qr'),
    recipient_info VARCHAR(255),
    access_count INT DEFAULT 0,
    expires_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (document_id) REFERENCES document_translations(id)
);
```

## Benefits of New Structure

### Scalability
- Each module can run independently
- Scale document translation separately from voice AI
- Load balance per service

### Maintainability
- Clear separation of concerns
- Easier to debug and test
- Independent deployment per module

### Performance
- Parallel processing of requests
- Dedicated resources per service
- Better caching strategies

### Developer Experience
- Modular development
- Easier onboarding
- Clear API contracts

## Timeline
- **Day 1**: Module separation (6 hours)
- **Day 2**: Document translation core (8 hours)
- **Day 3**: Sharing features (6 hours)
- **Day 4**: Integration & testing (8 hours)
- **Day 5**: Documentation & deployment (4 hours)
- **Total**: 32 hours (~4-5 working days)

## Success Metrics
- ✅ All existing features work after restructure
- ✅ Document translation accuracy >90%
- ✅ OCR confidence >85% for clear images
- ✅ Translation latency <10 seconds per page
- ✅ Sharing works across all methods
- ✅ Zero downtime deployment

## Next Steps
1. Get approval for architecture changes
2. Create module4_document_translation structure
3. Implement OCR service
4. Build translation engine
5. Add sharing capabilities
6. Update frontend UI
7. Write comprehensive tests
8. Update documentation
9. Deploy to production
