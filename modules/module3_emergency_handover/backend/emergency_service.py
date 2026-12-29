"""Module 11: Multilingual Emergency SOS & Humanitarian Help Hub."""

from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from modules.module1_voice_ai.backend.config.settings import write_module_output
from modules.module2_database_auth.backend.repository import repo

EMERGENCY_HELPLINES: List[Dict[str, Any]] = [
    {"id": "national", "name": "All-in-One Emergency", "number": "112", "color": "crimson", "icon": "sos", "desc": "Unified police, ambulance & fire dispatch across India & Europe."},
    {"id": "ambulance", "name": "Medical / Ambulance", "number": "108", "color": "rose", "icon": "medical", "desc": "24x7 emergency ambulance, accident, cardiac & trauma support."},
    {"id": "police", "name": "Police Assistance", "number": "100", "color": "indigo", "icon": "shield", "desc": "Immediate law enforcement, theft, assault & safety response."},
    {"id": "fire", "name": "Fire & Rescue", "number": "101", "color": "orange", "icon": "fire", "desc": "Fire brigade, gas leak, building collapse & rescue service."},
    {"id": "women", "name": "Women's Safety Helpline", "number": "181", "color": "violet", "desc": "24x7 confidential support & emergency rescue for women.", "icon": "heart"},
    {"id": "child", "name": "Childline Support", "number": "1098", "color": "teal", "desc": "Emergency care and protection for children in distress.", "icon": "star"},
    {"id": "senior", "name": "Senior Citizen Elderline", "number": "14567", "color": "amber", "desc": "Dedicated helpline for elderly health, safety & communication.", "icon": "sun"},
    {"id": "mental", "name": "Mental Health (Kiran)", "number": "1800-599-0019", "color": "emerald", "desc": "Free multilingual psychological crisis & counseling support.", "icon": "spark"},
]

EMERGENCY_PHRASES: Dict[str, Dict[str, str]] = {
    "medical": {
        "en-IN": "I need an ambulance and urgent medical help right now!",
        "hi-IN": "मुझे तुरंत एम्बुलेंस और चिकित्सा सहायता चाहिए!",
        "ta-IN": "எனக்கு உடனடியாக ஆம்புலன்ஸ் மற்றும் மருத்துவ உதவி தேவை!",
        "te-IN": "నాకు వెంటనే అంబులెన్స్ మరియు వైద్య సహాయం కావాలి!",
        "kn-IN": "ನನಗೆ ತಕ್ಷಣ ಆಂಬ್ಯುಲೆನ್ಸ್ ಮತ್ತು ವೈದ್ಯಕೀಯ ಸಹಾಯ ಬೇಕು!",
        "bn-IN": "আমার এখনই অ্যাম্বুলেন্স এবং জরুরি চিকিৎসা সাহায্য দরকার!",
        "es-ES": "¡Necesito una ambulancia y ayuda médica urgente ahora mismo!",
        "fr-FR": "J'ai besoin d'une ambulance et d'une aide médicale urgente tout de suite !",
    },
    "police": {
        "en-IN": "I am in danger. Please call the police immediately!",
        "hi-IN": "मैं खतरे में हूँ। कृपया तुरंत पुलिस को बुलाएं!",
        "ta-IN": "நான் ஆபத்தில் இருக்கிறேன். தயவுசெய்து உடனே காவல்துறையை அழையுங்கள்!",
        "te-IN": "నేను ప్రమాదంలో ఉన్నాను. దయచేసి వెంటనే పోలీసులను పిలవండి!",
        "kn-IN": "ನಾನು ಅಪಾಯದಲ್ಲಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ತಕ್ಷಣ ಪೊಲೀಸರಿಗೆ ಕರೆ ಮಾಡಿ!",
        "bn-IN": "আমি বিপদে আছি। অনুগ্রহ করে এখনই পুলিশকে ডাকুন!",
        "es-ES": "¡Estoy en peligro! ¡Por favor llame a la policía de inmediato!",
        "fr-FR": "Je suis en danger. Appelez la police immédiatement s'il vous plaît !",
    },
    "fire": {
        "en-IN": "There is a fire emergency here. Call the fire brigade!",
        "hi-IN": "यहाँ आग लग गई है! कृपया तुरंत फायर ब्रिगेड को बुलाएं!",
        "ta-IN": "இங்கே தீ விபத்து ஏற்பட்டுள்ளது! தீயணைப்பு படையை அழையுங்கள்!",
        "te-IN": "ఇక్కడ అగ్ని ప్రమాదం జరిగింది! ఫైర్ బ్రిగేడ్‌కు కాల్ చేయండి!",
        "kn-IN": "ಇಲ್ಲಿ ಬೆಂಕಿ ಅವಘಡ ಸಂಭವಿಸಿದೆ! ಅಗ್ನಿಶಾಮಕ ದಳಕ್ಕೆ ಕರೆ ಮಾಡಿ!",
        "bn-IN": "এখানে আগুন লেগেছে! দয়া করে ফায়ার ব্রিগেডকে ডাকুন!",
        "es-ES": "¡Hay un incendio aquí! ¡Llame a los bomberos!",
        "fr-FR": "Il y a un incendie ici ! Appelez les pompiers !",
    },
    "lost": {
        "en-IN": "I am lost and cannot speak the local language. Please help me reach safety.",
        "hi-IN": "मैं रास्ता भटक गया हूँ और स्थानीय भाषा नहीं बोल सकता। कृपया मेरी मदद करें।",
        "ta-IN": "நான் வழி தவறிவிட்டேன், உள்ளூர் மொழி தெரியாது. தயவுசெய்து உதவுங்கள்.",
        "te-IN": "నేను దారి తప్పిపోయాను, స్థానిక భాష రాదు. దయచేసి నాకు సహాయం చేయండి.",
        "kn-IN": "ನಾನು ದಾರಿ ತಪ್ಪಿದ್ದೇನೆ, ಸ್ಥಳೀಯ ಭಾಷೆ ತಿಳಿಯದು. ದಯವಿಟ್ಟು ಸಹಾಯ ಮಾಡಿ.",
        "bn-IN": "আমি পথ হারিয়ে ফেলেছি এবং স্থানীয় ভাষা জানি না। দয়া করে সাহায্য করুন।",
        "es-ES": "Estoy perdido y no hablo el idioma local. Por favor ayúdeme.",
        "fr-FR": "Je suis perdu et je ne parle pas la langue locale. Aidez-moi s'il vous plaît.",
    },
}

EMERGENCY_KEYWORDS = [
    "emergency", "sos", "ambulance", "heart attack", "chest pain", "accident",
    "bleeding", "call police", "fire emergency", "kidnap", "help me", "danger",
    "save me", "urgent help", "तुरंत मदद", "बचाओ", "एम्बुलेंस", "आपातकाल", "खतरा",
    "ஆபத்து", "உடனடி உதவி", "மருத்துவ உதவி", "ஆம்புலன்ஸ்",
    "అత్యవసర", "ప్రమాదం", "అంబులెన్స్",
    "ಅಪಾಯ", "ತುರ್ತು ಸಹಾಯ", "ಆಂಬ್ಯುಲೆನ್ಸ್",
    "জরুরি সাহায্য", "বিপদ", "অ্যাম্বুলেন্স",
    "socorro", "emergencia", "ambulancia", "urgence", "au secours",
]


def detect_emergency(text: str) -> Dict[str, Any]:
    low = (text or "").lower()
    matched = [k for k in EMERGENCY_KEYWORDS if k in low]
    if not matched:
        return {"is_emergency": False, "category": None, "helpline": None, "matched": []}
    category = "national"
    helpline = "112"
    if any(w in low for w in ["ambulance", "medical", "heart", "chest", "accident", "bleeding", "एम्बुलेंस", "ஆம்புலன்ஸ்", "అంబులెన్స్"]):
        category, helpline = "ambulance", "108"
    elif any(w in low for w in ["police", "kidnap", "attack", "theft", "danger", "खतरा", "ஆபத்து", "ప్రమాదం"]):
        category, helpline = "police", "100"
    elif any(w in low for w in ["fire", "आग", "தீ", "అగ్ని"]):
        category, helpline = "fire", "101"
    return {
        "is_emergency": True,
        "category": category,
        "helpline": helpline,
        "matched": matched[:4],
    }


class EmergencyHubService:
    """Manages multilingual emergency SOS alerts, spoken phrases, and helpline directory."""

    def get_directory(self) -> Dict[str, Any]:
        return {
            "helplines": EMERGENCY_HELPLINES,
            "phrases": EMERGENCY_PHRASES,
            "recent_alerts": repo.list_emergency_alerts()[:20],
        }

    def trigger_sos(
        self,
        category: str,
        message: str,
        language_code: str = "en-IN",
        reporter_name: str = "Anonymous User",
        phone_number: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        alert_code = f"SOS-{random.randint(10000, 99999)}"
        helpline = next((h for h in EMERGENCY_HELPLINES if h["id"] == category), EMERGENCY_HELPLINES[0])
        spoken_phrase = EMERGENCY_PHRASES.get(
            category if category in EMERGENCY_PHRASES else "medical", {}
        ).get(language_code, EMERGENCY_PHRASES["medical"]["en-IN"])

        location_text = (
            f"{latitude:.5f}, {longitude:.5f}" if latitude is not None and longitude is not None else "Not shared"
        )
        payload = {
            "alert_code": alert_code,
            "user_id": user_id,
            "reporter_name": reporter_name,
            "phone_number": phone_number,
            "category": category,
            "helpline_number": helpline["number"],
            "language_code": language_code,
            "message": message.strip() or spoken_phrase,
            "spoken_phrase": spoken_phrase,
            "latitude": latitude,
            "longitude": longitude,
            "location_text": location_text,
            "status": "dispatched",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        saved = repo.create_emergency_alert(payload)
        path = write_module_output(
            "module3_emergency_handover",
            f"sos_alerts/{alert_code}.json",
            saved,
        )
        saved["artifact_path"] = str(path)
        return saved


emergency_service = EmergencyHubService()
