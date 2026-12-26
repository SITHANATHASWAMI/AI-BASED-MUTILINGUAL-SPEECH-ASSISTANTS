# VoxTel Global — AI-Based Multilingual Voice Translator, Telecom Care & Emergency Safe-Route Platform

An inclusive, voice-first Final Year Capstone Project that breaks language barriers across **7,923 ISO 639-3 world languages** — featuring a **side-by-side Live Voice-to-Voice Translator**, **pre-login voice/type language detection** that translates the entire website, **MySQL 8.0 + Hybrid RAG Telecom AI Care**, **Google OAuth 2.0**, and an **Emergency SOS Hub with live GPS shortest safe-route navigation**.

## Key Features
- **Live Voice-to-Voice Translator (Primary View):** Speak or type in any source language (`Auto-detect` + 7,923 ISO 639-3 languages), swap (`⇄`) instantly, translate in real time (offline phrasebook + Google GTX + `deep-translator` fallback), hear natural neural speech output (`edge-tts` / `gTTS` / browser fallback), and replay bilingual history.
- **Pre-Login Language Detection:** Speak or type a greeting (e.g., `Vanakkam`, `नमस्ते`, `வணக்கம்`, `Hola`, `Bonjour`) before signing in — automatically switches the **Login page and entire website** into that language (with RTL support for Arabic/Urdu/Hebrew/Persian).
- **7,923 ISO 639-3 World Languages Catalog:** Searchable directory powered by `pycountry` (`8` Tier-1 neural voice + native NLG, `88` Tier-2 translation relay, `7,827` Tier-3 universal registry).
- **Telecom AI Care (RAG + MySQL 8.0):** Grounded answers for bills, 5G/broadband plans, roaming, and complaints using TF-IDF + LogisticRegression intent classification (**84.1% 4-fold CV**, 10 intents), hybrid RAG retrieval, and live **MySQL 8.0** account records.
- **Authentication & Personalization:** Email/password signup & login (salted PBKDF2-SHA256), **Google OAuth 2.0 Sign-In**, and guest demo mode — showing the signed-in user's name across the entire app.
- **Emergency SOS Hub & Shortest Safe Route:** Auto voice SOS detection, 8 helplines (`112`, `108`, `100`, `101`, `181`, `1098`, `14567`, `1800-599-0019`), spoken bystander phrases, live **Leaflet + OpenStreetMap + OSRM** GPS tracking, nearest Hospital/Police/Fire discovery, safety-scored shortest route, and spoken turn-by-turn directions.
- **Human-Agent Handover:** Multi-factor escalation scoring, priority queues, transcripts, and an interactive **Agent Console**.
- **Floating AI Copilot:** Accessible from every page on the website.

## Clean 3-Module Architecture (Each Module Stores Its Own `output/` Folder)
| Module | Directory | Responsibility |
| --- | --- | --- |
| **Module 1** | `modules/module1_voice_ai/` | STT normalization, 7,923-language catalog & detector, intent classifier, RAG retriever, multi-engine live translator, LLM/native NLG, neural TTS, pipeline orchestrator → `output/` |
| **Module 2** | `modules/module2_database_auth/` | MySQL 8.0 schema, ORM models, seed data, CRUD repository, signup/login & Google OAuth 2.0 → `output/` |
| **Module 3** | `modules/module3_emergency_handover/` | Emergency SOS Hub, spoken phrases, live GPS tracking, OpenStreetMap/OSRM safe-route engine & human-agent handover → `output/` |

## Quick Setup
1. **Install dependencies**
   ```powershell
   python -m pip install -r requirements.txt
   ```
2. **Configure `.env`** (copy `.env.example` → `.env`)
   ```env
   MYSQL_HOST=localhost
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=your_mysql_password
   MYSQL_DATABASE=voxtel_telecom

   # Optional Google OAuth 2.0
   GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your-google-client-secret
   GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/api/auth/google/callback

   # Optional OpenAI-compatible LLM / Whisper STT
   OPENAI_API_KEY=
   ```
3. **Initialize MySQL 8.0 database & seed data**
   ```powershell
   python modules/module2_database_auth/init_db.py
   ```
4. **Run the web app**
   ```powershell
   python run.py
   ```
   Open **http://127.0.0.1:8000** in Chrome or Edge.
5. **Run tests**
   ```powershell
   python -m pytest tests/ -v
   ```

## Google OAuth Redirect URI
In Google Cloud Console → Credentials → OAuth 2.0 Client, add:
- Authorized redirect URI: `http://127.0.0.1:8000/api/auth/google/callback`
- Authorized JavaScript origin: `http://127.0.0.1:8000`
