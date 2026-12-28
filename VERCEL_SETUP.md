# Vercel Deployment Setup for VoxTel Global

## 🚀 Environment Variables to Add in Vercel Dashboard

Go to your Vercel project → Settings → Environment Variables and add:

**Get a free API key from:** https://aistudio.google.com/apikey

```env
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-3.1-flash-lite
GEMINI_CHAT_MODEL=gemini-3.1-flash-lite
GEMINI_TRANSLATION_ENABLED=true
TTS_PROVIDER=edge
TTS_ENABLED=true
ALLOW_UNCONNECTED_DEMO=true
MYSQL_HOST=
MYSQL_DATABASE=voxtel_telecom
HANDOVER_SCORE_TRIGGER=0.60
```

## 📋 Deployment Checklist

- [x] Add all environment variables above
- [x] Redeploy the project (Vercel → Deployments → Redeploy)
- [x] Test API health: `https://your-app.vercel.app/api/health`
- [x] Verify Gemini connection in response: `"gemini_configured": true`

## 🎤 Testing Voice Features

1. Click "Try Demo Mode Instantly" on login page
2. Select language (or use Auto-detect)
3. Click microphone icon and speak: "What is my current bill?"
4. System should respond with:
   - ✅ Speech recognized (STT)
   - ✅ Language detected (8 core + 7,923 ISO)
   - ✅ Intent classified (BILL_INQUIRY)
   - ✅ RAG retrieval from telecom KB
   - ✅ Gemini LLM response
   - ✅ TTS audio playback

## 🌐 7,923 Language Support Test

Try these phrases:
- English: "Show me available 5G plans"
- Hindi: "मेरा बिल कितना है?"
- Tamil: "என் நெட்வொர்க் சிக்கல்"
- Swahili: "Ninahitaji msaada"
- French: "Quel est mon forfait actuel?"

## 🚨 Emergency SOS Test

Say: "I need an ambulance right now!"
- System should trigger emergency alert
- Show nearest hospitals with routing
- Provide helpline numbers

## 📞 Human Handover Test

Say: "I want to talk to a human agent"
- System creates handover ticket
- Agent dashboard shows pending request
- Live chat opens between customer and agent
