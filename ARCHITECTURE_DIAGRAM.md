# VoxTel Global - Architecture Diagram

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        VoxTel Global Platform                        │
│              AI-Based Multilingual Speech Assistant                  │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  │
        ┌─────────────────────────┴────────────────────────┐
        │                                                   │
        │              FastAPI Backend (api/)              │
        │        main.py + routes.py + settings.py         │
        │                                                   │
        └─────────────────────────┬────────────────────────┘
                                  │
                ┌─────────────────┼─────────────────┐
                │                 │                 │
                ▼                 ▼                 ▼
┌───────────────────────┬──────────────────┬──────────────────────┐
│                       │                  │                      │
│   FRONTEND LAYER      │   API GATEWAY    │   DATABASE LAYER    │
│                       │                  │                      │
├───────────────────────┼──────────────────┼──────────────────────┤
│                       │                  │                      │
│ • index.html          │ • /api/health    │ • MySQL 8.0          │
│ • document_           │ • /api/chat      │ • customers          │
│   translator.html     │ • /api/document  │ • conversations      │
│ • CSS (style.css,     │ • /api/languages │ • handover_tickets   │
│   enhancements.css)   │ • /api/emergency │ • kb_documents       │
│ • JS (voice AI,       │ • /api/auth      │ • document_          │
│   doc translator)     │                  │   translations       │
│                       │                  │                      │
└───────────────────────┴──────────────────┴──────────────────────┘


## 📦 Module Architecture (4 Independent Services)

┌──────────────────────────────────────────────────────────────────┐
│                         Module Layer                              │
└──────────────────────────────────────────────────────────────────┘
              │
              ├─── Module 1: Voice AI Service
              │    ├── stt_service.py         (Speech-to-Text)
              │    ├── language_detector.py   (7,923 languages)
              │    ├── intent_classifier.py   (ML classifier)
              │    ├── retriever.py           (RAG with FAISS)
              │    ├── llm_engine.py          (Gemini integration)
              │    ├── translator.py          (Multi-engine)
              │    ├── tts_service.py         (Text-to-Speech)
              │    ├── pipeline.py            (Orchestrator)
              │    └── output/                (Models, audio, cache)
              │
              ├─── Module 2: Database & Auth Service
              │    ├── connection.py          (MySQL connector)
              │    ├── models.py              (SQLAlchemy ORM)
              │    ├── repository.py          (CRUD operations)
              │    ├── auth_service.py        (JWT + OAuth)
              │    ├── init_db.py             (Schema setup)
              │    ├── seed_data.py           (Test data)
              │    └── output/                (DB snapshots)
              │
              ├─── Module 3: Emergency & Handover Service
              │    ├── emergency_service.py   (SOS directory)
              │    ├── routing_service.py     (GPS + OpenStreetMap)
              │    ├── escalation_engine.py   (Handover logic)
              │    ├── ticket_service.py      (Queue management)
              │    └── output/                (Location logs)
              │
              └─── Module 4: Document Translation Service 🆕
                   ├── document_processor.py  (File upload)
                   ├── ocr_service.py         (Gemini Vision + Tesseract)
                   ├── translation_engine.py  (Multi-language)
                   ├── sharing_service.py     (Email/WhatsApp/QR)
                   ├── routes.py              (API endpoints)
                   ├── models.py              (Pydantic schemas)
                   └── output/                (Uploads, translated, QR codes)


## 🔄 Module 4 Data Flow

┌─────────────┐
│   Browser   │
└──────┬──────┘
       │ 1. Upload file (POST /api/document/upload)
       ▼
┌─────────────────────────────────────────┐
│   document_processor.py                 │
│   • Validate file (type, size)          │
│   • Save to uploads/                    │
│   • Determine processing method         │
└──────┬──────────────────────────────────┘
       │ 2. Extract text
       ▼
┌─────────────────────────────────────────┐
│   ocr_service.py                        │
│   • Gemini Vision API (95% confidence)  │
│   • OR Tesseract OCR (80-90%)           │
│   • Multi-page PDF support              │
│   • Language detection                  │
└──────┬──────────────────────────────────┘
       │ 3. Translate text
       ▼
┌─────────────────────────────────────────┐
│   translation_engine.py                 │
│   • Use Module 1 translator             │
│   • Batch process multiple languages    │
│   • Generate PDF/DOCX/TXT outputs       │
│   • Save to translated/                 │
└──────┬──────────────────────────────────┘
       │ 4. Share document
       ▼
┌─────────────────────────────────────────┐
│   sharing_service.py                    │
│   • Generate share code (MD5)           │
│   • Create QR code (qrcode library)     │
│   • WhatsApp integration                │
│   • Email delivery (optional)           │
│   • Track access count                  │
└──────┬──────────────────────────────────┘
       │ 5. Return result
       ▼
┌─────────────┐
│   Browser   │
│   • Download files                      │
│   • Share links                         │
│   • View QR code                        │
└─────────────┘


## 🌐 API Endpoint Map

┌──────────────────────────────────────────────────────────────────┐
│                      API Endpoints (40+)                          │
└──────────────────────────────────────────────────────────────────┘

MODULE 1: Voice AI
├── POST   /api/chat                    (Voice pipeline)
├── POST   /api/voice/upload            (Audio upload)
├── GET    /api/languages/catalog       (7,923 languages)
├── POST   /api/languages/detect        (Language detection)
├── POST   /api/translate               (Live translation)
└── GET    /api/sessions/{id}/turns     (Chat history)

MODULE 2: Auth & Database
├── POST   /api/auth/signup             (Email signup)
├── POST   /api/auth/login              (Email login)
├── POST   /api/auth/demo               (Guest access)
├── GET    /api/auth/google/url         (OAuth URL)
├── GET    /api/auth/google/callback    (OAuth callback)
├── GET    /api/customers               (List customers)
└── POST   /api/complaints              (Create complaint)

MODULE 3: Emergency & Handover
├── GET    /api/emergency/directory     (SOS contacts)
├── POST   /api/emergency/sos           (Trigger SOS)
├── POST   /api/emergency/route         (Get safe route)
├── POST   /api/emergency/track         (GPS tracking)
├── POST   /api/handovers/request       (Request agent)
├── GET    /api/handovers               (List tickets)
└── PATCH  /api/handovers/{code}        (Update ticket)

MODULE 4: Document Translation 🆕
├── POST   /api/document/upload         (Upload & translate)
├── GET    /api/document/{id}/status    (Check status)
├── GET    /api/document/{id}/result    (Get result)
├── GET    /api/document/{id}/download/{file} (Download)
├── POST   /api/document/{id}/share     (Create share)
├── GET    /api/document/shared/{code}  (Access shared)
├── GET    /api/document/qr/{file}      (Get QR code)
├── DELETE /api/document/shared/{code}  (Revoke share)
└── GET    /api/document/formats        (Supported formats)


## 🔐 Security Layer

┌──────────────────────────────────────────────────────────────────┐
│                        Security Features                          │
└──────────────────────────────────────────────────────────────────┘

Authentication
├── JWT tokens (Module 2)
├── PBKDF2-SHA256 password hashing
├── Google OAuth 2.0
└── Guest demo mode

Authorization
├── Customer-based access control
├── Share link expiry (72 hours)
├── Access count tracking
└── Link revocation

File Security
├── File type validation
├── File size limits (10MB)
├── Virus scanning (future)
└── Secure file paths

API Security
├── CORS middleware
├── Input validation (Pydantic)
├── Rate limiting (future)
└── Error handling


## 🚀 Deployment Architecture

┌──────────────────────────────────────────────────────────────────┐
│                      Vercel Deployment                            │
└──────────────────────────────────────────────────────────────────┘

Production (Vercel)
├── Serverless Functions
│   ├── FastAPI app → Vercel Function
│   ├── Cold start: ~1-2 seconds
│   └── Auto-scaling on demand
│
├── Environment Variables
│   ├── GEMINI_API_KEY
│   ├── TTS_PROVIDER=edge
│   └── ALLOW_UNCONNECTED_DEMO=true
│
├── Static Assets
│   ├── /frontend → CDN
│   ├── /css → Cached
│   └── /js → Cached
│
└── Database
    ├── Option 1: MySQL (external)
    ├── Option 2: Demo mode (in-memory)
    └── Option 3: Supabase/PlanetScale

Local Development
├── python run.py
├── MySQL 8.0 (localhost)
├── All modules enabled
└── http://127.0.0.1:8000


## 📊 Performance Metrics

┌──────────────────────────────────────────────────────────────────┐
│                    Response Time Targets                          │
└──────────────────────────────────────────────────────────────────┘

Voice Pipeline (Module 1)
├── STT: 150ms (target <200ms) ✅
├── Language Detection: 80ms (target <100ms) ✅
├── Intent Classification: 120ms (target <150ms) ✅
├── RAG Retrieval: 200ms (target <300ms) ✅
├── LLM Response: 1200ms (target <2000ms) ✅
├── TTS Synthesis: 400ms (target <500ms) ✅
└── Total: ~2150ms (target <3000ms) ✅

Document Translation (Module 4)
├── Upload: <100ms ✅
├── OCR (per page): 2-5s (target <10s) ✅
├── Translation (1000 words): <3s ✅
├── PDF Generation: 1-2s per page ✅
├── QR Code: <200ms ✅
└── Total (1 page): ~5-8s (target <10s) ✅


## 🔧 Technology Stack

┌──────────────────────────────────────────────────────────────────┐
│                       Tech Stack by Layer                         │
└──────────────────────────────────────────────────────────────────┘

Backend
├── Python 3.9+
├── FastAPI 0.115+
├── Uvicorn (ASGI server)
├── Pydantic (validation)
├── SQLAlchemy (ORM)
└── PyMySQL (database)

AI/ML
├── Google Gemini 1.5 Flash (LLM + Vision)
├── OpenAI Whisper (STT)
├── Scikit-learn (ML models)
├── FAISS (vector search)
├── Sentence-BERT (embeddings)
└── Tesseract OCR (fallback)

Translation
├── Google Gemini (primary)
├── Deep Translator (fallback)
├── LangDetect (detection)
└── Pycountry (catalog)

Document Processing
├── Pillow (images)
├── pdf2image (PDF conversion)
├── PyPDF2 (PDF manipulation)
├── python-docx (DOCX)
├── reportlab (PDF generation)
└── qrcode (QR codes)

Frontend
├── HTML5 + CSS3
├── Vanilla JavaScript
├── Web Speech API
├── Fetch API
└── Responsive design

Deployment
├── Vercel (hosting)
├── GitHub (version control)
├── MySQL 8.0 (database)
└── Edge-TTS (speech)


## 📈 Scalability Plan

┌──────────────────────────────────────────────────────────────────┐
│                      Future Scalability                           │
└──────────────────────────────────────────────────────────────────┘

Horizontal Scaling
├── Module 1 → Dedicated voice service
├── Module 2 → Separate auth service
├── Module 3 → Emergency microservice
├── Module 4 → Document processing service
└── Load balancer (Nginx/Cloudflare)

Vertical Scaling
├── Database: Read replicas
├── Cache: Redis for sessions
├── CDN: Static asset delivery
├── Queue: RabbitMQ for async tasks
└── Storage: S3/GCS for files

Performance Optimization
├── Database indexing
├── Query optimization
├── Caching strategies
├── Connection pooling
└── Async processing


## 🎯 Module Independence Matrix

┌──────────────────────────────────────────────────────────────────┐
│          Can Each Module Run Independently?                       │
└──────────────────────────────────────────────────────────────────┘

                    M1    M2    M3    M4
Module 1 (Voice)    ✅    ⚠️    ✅    ✅
Module 2 (Auth)     ✅    ✅    ✅    ⚠️
Module 3 (Emergency)✅    ⚠️    ✅    ✅
Module 4 (Document) ⚠️    ⚠️    ✅    ✅

Legend:
✅ = Fully independent
⚠️ = Soft dependency (can work with fallback)
❌ = Hard dependency (requires other module)

Dependencies:
• Module 1 ← Module 2: Optional (demo mode available)
• Module 4 ← Module 1: Uses translator (soft dependency)
• Module 4 ← Module 2: Uses customer_id (optional)
• Module 3 ← Module 2: Uses customer context (optional)


---

**Last Updated**: December 28, 2024  
**Version**: 2.0 (Post-Restructure)  
**Total Modules**: 4 independent services  
**Total API Endpoints**: 40+  
**Supported Languages**: 7,923  
**Deployment**: Vercel + GitHub
