# AI-Based Multilingual Speech Assistant — VoxTel Global

**Final Year Project** | AI + Telecom + Multilingual + Emergency Services  
**Live Demo:** https://ai-based-mutilingual-speech-assista-three.vercel.app  
**GitHub:** https://github.com/SITHANATHASWAMI/AI-BASED-MUTILINGUAL-SPEECH-ASSISTANTS  

---

## Project Structure

```
AI-BASED-MULTILINGUAL-SPEECH-ASSISTANT/
└── modules/
    ├── module1_voice_ai/
    │   ├── backend/        ← STT, Intent, RAG, Gemini LLM, TTS, Translator
    │   │   ├── api/        ← FastAPI main.py + routes.py
    │   │   └── config/     ← settings.py (env vars, DB config)
    │   ├── frontend/       ← index.html, CSS, JS (main app UI)
    │   └── output/         ← Models, audio, traces, predictions
    ├── module2_database_auth/
    │   ├── backend/        ← MySQL connection, models, auth, repository
    │   ├── frontend/       ← Account UI assets
    │   └── output/         ← DB snapshots, login events
    ├── module3_emergency_handover/
    │   ├── backend/        ← Emergency service, routing, ticket, escalation
    │   ├── frontend/       ← Route map JS, SOS UI assets
    │   └── output/         ← Routes, SOS alerts, handover tickets
    ├── module4_document_translation/
    │   ├── backend/        ← OCR, document processor, translation engine, sharing
    │   ├── frontend/       ← document_translator.html, JS, CSS
    │   └── output/         ← Uploads, translated files, QR codes
    ├── config/             ← .env.example, vercel.json, requirements.txt, .gitignore
    │   └── env/            ← .env (not committed), .env.example
    ├── docs/               ← All project documentation (.md files)
    ├── tests/              ← Test suite (pytest)
    └── run.py              ← Local app launcher
```

---

## Modules

### Module 1 — Voice AI
- **STT:** Web Speech API + OpenAI Whisper
- **Intent Detection:** TF-IDF + Logistic Regression (15 intents)
- **RAG:** TF-IDF cosine similarity over telecom knowledge base
- **LLM:** Google Gemini 1.5 Flash (primary) + OpenAI GPT-4o-mini (fallback)
- **TTS:** Microsoft Edge Neural TTS + gTTS fallback
- **Translation:** 7,923 languages via Gemini + deep-translator + phrasebook

### Module 2 — Database & Auth
- **Database:** MySQL 8.0 (`voxtel_telecom`)
- **Tables:** customers, service_packages, bills, complaints, subscriptions, kb_documents + 7 more
- **Auth:** Email/password + Google OAuth 2.0
- **Demo Mode:** In-memory sample data when MySQL unavailable

### Module 3 — Emergency & Handover
- **Routing:** OSRM (OpenStreetMap) shortest path + 3-tier fallback
- **Travel Modes:** Driving (40 km/h) + Walking (5 km/h)
- **Safety Scoring:** 60-98 scale based on major roads
- **SOS:** Live GPS tracking, nearest hospital/police/fire station
- **Handover:** Human agent queue with real-time ticket management

### Module 4 — Document Translation
- **OCR:** Gemini Vision API (primary) + Tesseract (local fallback)
- **Formats:** JPG, PNG, PDF, DOCX, TXT → PDF, DOCX, TXT output
- **Languages:** 7,923 languages
- **Sharing:** Email, WhatsApp, QR code, public link

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/SITHANATHASWAMI/AI-BASED-MUTILINGUAL-SPEECH-ASSISTANTS.git
cd AI-BASED-MUTILINGUAL-SPEECH-ASSISTANTS

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp modules/config/env/.env.example modules/config/env/.env
# Edit .env and add: GEMINI_API_KEY, MYSQL_PASSWORD

# 4. Initialize database (optional)
python modules/module2_database_auth/backend/init_db.py

# 5. Run
python modules/run.py
# Access at: http://localhost:8000
```

---

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `GEMINI_API_KEY` | Google Gemini API key | ✅ Yes |
| `MYSQL_HOST` | MySQL host (use remote for Vercel) | For live DB |
| `MYSQL_USER` | MySQL username | For live DB |
| `MYSQL_PASSWORD` | MySQL password | For live DB |
| `MYSQL_DATABASE` | Database name (`voxtel_telecom`) | For live DB |
| `OPENAI_API_KEY` | OpenAI API key (optional fallback) | ❌ No |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID | ❌ No |
| `GOOGLE_CLIENT_SECRET` | Google OAuth secret | ❌ No |

---

## Database

**Name:** `voxtel_telecom`  
**Engine:** MySQL 8.0 with utf8mb4  
**Tables:** 13 total

| Table | Records |
|-------|---------|
| customers | 5 sample customers |
| service_packages | 5 plans (Starter to Enterprise) |
| customer_subscriptions | 5 subscriptions |
| bills | Multiple billing records |
| complaints | Support tickets |
| kb_documents | Knowledge base for RAG |
| conversation_sessions | Chat history |
| conversation_turns | Message logs |
| handover_tickets | Human agent queue |
| users | Auth accounts |
| auth_sessions | Login sessions |
| module_outputs | Artifact registry |
| emergency_alerts | SOS logs |

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Main app (index.html) |
| GET | `/document-translator` | Document translator page |
| GET | `/health` | Health check |
| POST | `/api/chat` | Voice AI pipeline |
| POST | `/api/stt` | Speech-to-text |
| POST | `/api/tts` | Text-to-speech |
| GET | `/api/languages` | 7,923 language catalog |
| POST | `/api/languages/detect` | Detect language |
| POST | `/api/translate` | Translate text |
| GET | `/api/customers` | Customer list |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/signup` | Register |
| GET | `/api/emergency/route` | Emergency routing |
| POST | `/api/document/upload` | Upload & translate document |
| GET | `/api/document/{id}/status` | Translation status |
| GET | `/api/document/{id}/download/{file}` | Download result |

---

## Deployment

**Platform:** Vercel (Hobby plan)  
**Function:** `modules/module1_voice_ai/backend/api/main.py`  
**Timeout:** 60 seconds  

**Vercel Limitations:**
- No system binaries (Tesseract OCR not available → use Gemini OCR)
- 4.5MB upload limit (use files < 4MB)
- Localhost MySQL not reachable (set remote MySQL in env vars)

---

## Test Results

```
Tests: modules/tests/test_pipeline.py
Run: python -m pytest modules/tests/ -v

✅ STT pipeline test
✅ Intent classification (15 intents)
✅ RAG retrieval
✅ Language detection (8 core languages)
✅ Translation engine
✅ Emergency routing
✅ Human handover escalation
✅ Module outputs
```

---

## Technologies

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, FastAPI, SQLAlchemy |
| AI/LLM | Google Gemini 1.5 Flash, OpenAI GPT-4o-mini |
| STT | Web Speech API, OpenAI Whisper |
| TTS | Microsoft Edge Neural TTS, gTTS |
| Translation | Gemini LLM, deep-translator, ISO 639-3 |
| OCR | Gemini Vision API, Tesseract |
| Routing | OSRM, OpenStreetMap, Leaflet.js |
| Database | MySQL 8.0, SQLAlchemy ORM |
| Frontend | Vanilla JS, HTML5, CSS3 |
| Deployment | Vercel, GitHub |

---

*Last updated: December 30, 2026*  
*Student: SITHANATHASWAMI*
