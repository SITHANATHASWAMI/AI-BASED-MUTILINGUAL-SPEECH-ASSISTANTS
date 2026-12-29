# AI-Based Multilingual Speech Assistant

> Full documentation lives in **[modules/docs/README.md](modules/docs/README.md)**

## Project Structure

```
modules/
├── module1_voice_ai/        ← Voice AI (STT, Intent, RAG, Gemini, TTS)
│   ├── backend/             ← Python backend files + api/ + config/
│   ├── frontend/            ← HTML, CSS, JS
│   └── output/              ← Models, audio, traces
├── module2_database_auth/   ← MySQL, Auth, User Management
│   ├── backend/
│   ├── frontend/
│   └── output/
├── module3_emergency_handover/ ← Emergency Routing, SOS, Handover
│   ├── backend/
│   ├── frontend/
│   └── output/
├── module4_document_translation/ ← OCR, Document Translation, Sharing
│   ├── backend/
│   ├── frontend/
│   └── output/
├── config/                  ← .env, .gitignore, vercel.json, requirements.txt
│   └── env/                 ← .env, .env.example
├── docs/                    ← All project documentation (.md files)
├── tests/                   ← Test suite
└── run.py                   ← App launcher
```

## Quick Start

```bash
python run.py
```

## Live Demo
https://ai-based-mutilingual-speech-assista-three.vercel.app
