"""Native-script grounded telecom response templates for all supported languages."""

from __future__ import annotations

from typing import Any, Dict, Optional


def render_native_reply(
    lang_code: str,
    intent: str,
    ctx: Dict[str, Any],
) -> Optional[str]:
    """Return a natural, spoken-ready native-script telecom response when online translation/LLM is unavailable."""
    if lang_code.startswith("en"):
        return None

    name = ctx.get("name", "Customer")
    bill_no = ctx.get("bill_number", "")
    period = ctx.get("billing_period", "")
    currency = ctx.get("currency", "INR")
    balance = ctx.get("balance", "0.00")
    due_date = ctx.get("due_date", "")
    ticket = ctx.get("ticket_number", "")
    cmp_status = ctx.get("complaint_status", "")
    ho_ticket = ctx.get("handover_ticket", "HO-PENDING")
    ho_queue = ctx.get("handover_queue", "Customer Care")
    plan_name = ctx.get("plan_name", "VoxTel")
    pkg_summary = ctx.get("pkg_summary", "")

    templates: Dict[str, Dict[str, str]] = {
        "hi-IN": {
            "greeting": f"नमस्ते {name}! वॉक्सटेल वॉइस केयर में आपका स्वागत है। आप अपनी पसंदीदा भाषा में बिल, 5G प्लान, रोमिंग या शिकायत की स्थिति पूछ सकते हैं।",
            "bill_inquiry": f"{name}, आपका {period} का बकाया बिल ({bill_no}) {currency} {balance} है, जिसकी अंतिम तिथि {due_date} है। आप UPI, कार्ड या वॉक्सटेल ऐप से आसानी से भुगतान कर सकते हैं।",
            "bill_paid": f"अच्छी खबर है {name}! आपका कोई बकाया बिल नहीं है। आपका पिछला बिल ({bill_no}) पहले ही भुगतान किया जा चुका है।",
            "package_inquiry": f"हमारे प्रमुख वॉक्सटेल पैकेज हैं: {pkg_summary}। आपका सक्रिय प्लान {plan_name} है। क्या आप अपग्रेड करना चाहते हैं?",
            "complaint_status": f"{name}, आपकी शिकायत {ticket} की वर्तमान स्थिति '{cmp_status}' है। हमारी टीम इस पर काम कर रही है और SMS द्वारा अपडेट देगी।",
            "complaint_register": f"मैंने आपकी नई शिकायत दर्ज कर ली है, {name}। आपका टिकट नंबर {ticket} है। हमारी टीम 24 घंटे के भीतर समाधान करेगी।",
            "roaming_info": f"{name}, ग्लोबल रोम 10D पैक ₹1499 में 110+ देशों में 10 GB डेटा और 250 मिनट देता है। यात्रा से 2 घंटे पहले इसे ऐप से सक्रिय करें।",
            "handover": f"मैं समझता हूँ कि आपको तुरंत सहायता चाहिए, {name}। मैंने प्राथमिकता हैंडओवर टिकट {ho_ticket} बना दिया है और आपको हमारी {ho_queue} टीम से जोड़ रहा हूँ।",
        },
        "ta-IN": {
            "greeting": f"வணக்கம் {name}! VoxTel குரல் சேவைக்கு வரவேற்கிறோம். பில், 5G திட்டங்கள், ரோமிங் அல்லது புகார் நிலை பற்றி உங்கள் மொழியில் கேட்கலாம்.",
            "bill_inquiry": f"{name}, உங்களது {period} நிலுவை பில் ({bill_no}) {currency} {balance} ஆகும். கடைசி தேதி {due_date}. UPI அல்லது VoxTel செயலி மூலம் எளிதாக செலுத்தலாம்.",
            "bill_paid": f"நல்ல செய்தி {name}! உங்களுக்கு எந்த நிலுவை பில்லும் இல்லை. கடைசி பில் ({bill_no}) செலுத்தப்பட்டுவிட்டது.",
            "package_inquiry": f"எங்கள் சிறந்த VoxTel பேக்கேஜ்கள்: {pkg_summary}. உங்களது தற்போதைய திட்டம் {plan_name}.",
            "complaint_status": f"{name}, உங்களது புகார் {ticket} தற்போது '{cmp_status}' நிலையில் உள்ளது. எங்கள் குழு விரைவில் தீர்வு காணும்.",
            "complaint_register": f"உங்களது புதிய புகார் பதிவு செய்யப்பட்டது, {name}. டிக்கெட் எண் {ticket}. 24 மணி நேரத்திற்குள் தீர்வு வழங்கப்படும்.",
            "roaming_info": f"{name}, Global Roam 10D பேக் ₹1499-க்கு 110+ நாடுகளில் 10 GB டேட்டா மற்றும் 250 நிமிடங்களை வழங்குகிறது.",
            "handover": f"{name}, உங்களுக்காக முன்னுரிமை டிக்கெட் {ho_ticket} உருவாக்கி {ho_queue} குழுவிற்கு அனுப்பியுள்ளேன். ஒரு முகவர் விரைவில் இணைவார்.",
        },
        "te-IN": {
            "greeting": f"నమస్కారం {name}! VoxTel వాయిస్ కేర్‌కు స్వాగతం. మీ బిల్లు, 5G ప్లాన్లు, రోమింగ్ లేదా ఫిర్యాదు స్థితి గురించి అడగవచ్చు.",
            "bill_inquiry": f"{name}, మీ {period} బాకీ బిల్లు ({bill_no}) {currency} {balance}. చివరి తేదీ {due_date}. మీరు UPI లేదా VoxTel యాప్ ద్వారా సులభంగా చెల్లించవచ్చు.",
            "bill_paid": f"శుభవార్త {name}! మీకు ఎలాంటి బాకీ బిల్లు లేదు. మీ చివరి బిల్లు ({bill_no}) ఇప్పటికే చెల్లించబడింది.",
            "package_inquiry": f"మా ప్రముఖ VoxTel ప్యాకేజీలు: {pkg_summary}. మీ ప్రస్తుత ప్లాన్ {plan_name}.",
            "complaint_status": f"{name}, మీ ఫిర్యాదు {ticket} ప్రస్తుతం '{cmp_status}' స్థితిలో ఉంది. మా బృందం SMS ద్వారా అప్‌డేట్‌లు పంపుతుంది.",
            "complaint_register": f"మీ కొత్త ఫిర్యాదు నమోదు చేయబడింది, {name}. టికెట్ నంబర్ {ticket}. 24 గంటల్లో పరిష్కారం అందుతుంది.",
            "roaming_info": f"{name}, Global Roam 10D ప్యాక్ ₹1499 తో 110+ దేశాల్లో 10 GB డేటా మరియు 250 నిమిషాలు అందిస్తుంది.",
            "handover": f"{name}, మీ కోసం ప్రాధాన్యత టికెట్ {ho_ticket} సృష్టించి {ho_queue} బృందానికి పంపబడింది. త్వరలో ఒక ఏజెంట్ మిమ్మల్ని సంప్రదిస్తారు.",
        },
        "kn-IN": {
            "greeting": f"ನಮಸ್ಕಾರ {name}! VoxTel ವಾಯ್ಸ್ ಕೇರ್‌ಗೆ ಸ್ವಾಗತ. ನಿಮ್ಮ ಬಿಲ್, ಪ್ಯಾಕೇಜ್‌ಗಳು, ರೋಮಿಂಗ್ ಅಥವಾ ದೂರಿನ ಸ್ಥಿತಿ ಬಗ್ಗೆ ಕೇಳಬಹುದು.",
            "bill_inquiry": f"{name}, ನಿಮ್ಮ {period} ಬಾಕಿ ಬಿಲ್ ({bill_no}) {currency} {balance} ಆಗಿದೆ. ಕೊನೆಯ ದಿನಾಂಕ {due_date}. UPI ಅಥವಾ VoxTel ಆ್ಯಪ್ ಮೂಲಕ ಪಾವತಿಸಬಹುದು.",
            "bill_paid": f"ಶುಭ ಸುದ್ದಿ {name}! ಯಾವುದೇ ಬಾಕಿ ಬಿಲ್ ಇಲ್ಲ. ನಿಮ್ಮ ಹಿಂದಿನ ಬಿಲ್ ({bill_no}) ಪಾವತಿಯಾಗಿದೆ.",
            "package_inquiry": f"ನಮ್ಮ ಜನಪ್ರಿಯ VoxTel ಪ್ಯಾಕೇಜ್‌ಗಳು: {pkg_summary}. ನಿಮ್ಮ ಪ್ರಸ್ತುತ ಪ್ಲಾನ್ {plan_name}.",
            "complaint_status": f"{name}, ನಿಮ್ಮ ದೂರು {ticket} ಪ್ರಸ್ತುತ '{cmp_status}' ಸ್ಥಿತಿಯಲ್ಲಿದೆ.",
            "complaint_register": f"ನಿಮ್ಮ ಹೊಸ ದೂರನ್ನು ದಾಖಲಿಸಲಾಗಿದೆ, {name}. ಟಿಕೆಟ್ ಸಂಖ್ಯೆ {ticket}.",
            "roaming_info": f"{name}, Global Roam 10D ಪ್ಯಾಕ್ ₹1499ಕ್ಕೆ 110+ ದೇಶಗಳಲ್ಲಿ 10 GB ಡೇಟಾ ಮತ್ತು 250 ನಿಮಿಷಗಳನ್ನು ನೀಡುತ್ತದೆ.",
            "handover": f"{name}, ಆದ್ಯತಾ ಟಿಕೆಟ್ {ho_ticket} ರಚಿಸಿ {ho_queue} ತಂಡಕ್ಕೆ ವರ್ಗಾಯಿಸಲಾಗಿದೆ.",
        },
        "bn-IN": {
            "greeting": f"নমস্কার {name}! VoxTel ভয়েস কেয়ারে স্বাগতম। আপনি বিল, 5G প্যাকেজ, রোমিং বা অভিযোগের অবস্থা সম্পর্কে জিজ্ঞাসা করতে পারেন।",
            "bill_inquiry": f"{name}, আপনার {period} মাসের বকেয়া বিল ({bill_no}) {currency} {balance}, শেষ তারিখ {due_date}। UPI বা VoxTel অ্যাপ দিয়ে সহজেই পরিশোধ করতে পারেন।",
            "bill_paid": f"ভালো খবর {name}! আপনার কোনো বকেয়া বিল নেই। সর্বশেষ বিল ({bill_no}) পরিশোধ করা হয়েছে।",
            "package_inquiry": f"আমাদের জনপ্রিয় VoxTel প্যাকেজগুলো হলো: {pkg_summary}। আপনার বর্তমান প্ল্যান {plan_name}।",
            "complaint_status": f"{name}, আপনার অভিযোগ {ticket} বর্তমানে '{cmp_status}' অবস্থায় রয়েছে।",
            "complaint_register": f"আপনার নতুন অভিযোগ নথিভুক্ত হয়েছে, {name}। টিকিট নম্বর {ticket}।",
            "roaming_info": f"{name}, Global Roam 10D প্যাক ₹1499 মূল্যে 110+ দেশে 10 GB ডেটা ও 250 মিনিট দেয়।",
            "handover": f"{name}, আমি অগ্রাধিকার টিকিট {ho_ticket} তৈরি করে {ho_queue} টিমে পাঠিয়েছি।",
        },
        "es-ES": {
            "greeting": f"¡Hola {name}! Bienvenido a VoxTel Voice Care. Puedes consultar tu factura, planes 5G, itinerancia o el estado de tus quejas en tu idioma.",
            "bill_inquiry": f"{name}, tu factura pendiente de {period} ({bill_no}) es de {currency} {balance}, con vencimiento el {due_date}. Puedes pagar fácilmente por UPI, tarjeta o la app VoxTel.",
            "bill_paid": f"¡Buenas noticias, {name}! No tienes saldo pendiente. Tu última factura ({bill_no}) ya está pagada.",
            "package_inquiry": f"Nuestros paquetes más populares son: {pkg_summary}. Tu plan actual es {plan_name}.",
            "complaint_status": f"{name}, tu queja {ticket} está actualmente en estado '{cmp_status}'. Recibirás actualizaciones por SMS.",
            "complaint_register": f"He registrado tu nueva queja, {name}. Tu número de ticket es {ticket}. Nuestro plazo estimado es de 24 horas.",
            "roaming_info": f"{name}, el paquete Global Roam 10D cuesta INR 1499 e incluye 10 GB y 250 minutos en más de 110 países.",
            "handover": f"{name}, he creado el ticket prioritario {ho_ticket} y he transferido tu conversación al equipo de {ho_queue}. Un agente humano te atenderá enseguida.",
        },
        "fr-FR": {
            "greeting": f"Bonjour {name} ! Bienvenue sur VoxTel Voice Care. Vous pouvez demander votre facture, nos forfaits 5G, l'itinérance ou le statut d'une plainte.",
            "bill_inquiry": f"{name}, votre facture impayée de {period} ({bill_no}) est de {currency} {balance}, à régler avant le {due_date}.",
            "bill_paid": f"Bonne nouvelle {name} ! Vous n'avez aucun solde impayé. Votre dernière facture ({bill_no}) est réglée.",
            "package_inquiry": f"Nos forfaits VoxTel populaires sont : {pkg_summary}. Votre forfait actuel est {plan_name}.",
            "complaint_status": f"{name}, votre plainte {ticket} est actuellement au statut '{cmp_status}'.",
            "complaint_register": f"J'ai enregistré votre nouvelle plainte, {name}. Votre numéro de ticket est {ticket}.",
            "roaming_info": f"{name}, le pack Global Roam 10D à 1499 INR inclut 10 Go et 250 minutes dans plus de 110 pays.",
            "handover": f"{name}, j'ai créé le ticket prioritaire {ho_ticket} et transféré votre dossier à l'équipe {ho_queue}.",
        },
    }

    lang_map = templates.get(lang_code)
    if not lang_map:
        return None
    return lang_map.get(intent)
