/* Whole-site internationalization engine: instant native translations for Tier 1 + live API translation for 7,923 ISO 639-3 languages */
window.VoxTelSiteI18n = (() => {
  const STORAGE_KEY = "voxtel_ui_lang";
  const RTL_PREFIXES = ["ar", "ur", "fa", "he", "ps", "sd"];
  const cache = {};

  const DICT = {
    "en-IN": {
      detect_banner_title: "Step 1 · Speak or type to auto-detect your language",
      detect_banner_placeholder: "Speak or type anything in your language (e.g., नमस्ते, வணக்கம், Hola, Swahili)…",
      detect_btn: "Detect",
      hero_title_pre: "Telecom AI voice care. Built for",
      hero_title_num: "8 core languages.",
      hero_desc: "Speak naturally in your preferred language for bills, 5G plans, network troubleshooting, complaints, and live human-agent handover — powered by STT, Intent Detection, RAG, Gemini LLM, and Neural TTS.",
      hero_sos_btn: "🚨 Need Immediate Emergency Help? Open SOS Hub",
      tab_login: "Log In",
      tab_signup: "Create Account",
      login_heading: "Welcome back!",
      signup_heading: "Create your VoxTel account",
      auth_sub: "Sign in to access your multilingual voice assistant, emergency contacts, and account.",
      google_btn: "Continue with Google",
      or_email: "or continue with",
      lbl_your_name: "Your Name",
      lbl_full_name: "Full Name",
      lbl_email: "Email Address",
      lbl_password: "Password",
      lbl_phone: "Phone (optional)",
      lbl_pref_lang: "Preferred Language",
      login_submit: "Log In to VoxTel",
      signup_submit: "Create Free Account",
      demo_btn: "Try Demo Mode Instantly",
      demo_name_ph: "Your name for demo (optional)",
      nav_voice: "Voice",
      nav_sos: "SOS Hub",
      nav_langs: "Languages",
      nav_plans: "Plans",
      nav_agents: "Agents",
      nav_modules: "Modules (3)",
      nav_compare: "Compare",
      exit_btn: "Exit",
      voice_heading: "Speak naturally in your language",
      voice_caption: "Tested STT, Intent, RAG & Neural TTS on 8 core languages (EN, HI, TA, TE, KN, BN, ES, FR) + Gemini LLM text translation for ISO 639-3 IDs.",
      voice_on: "🔊 Voice On",
      voice_off: "🔇 Voice Off",
      new_chat: "New Chat",
      chat_ph: "Ask about bills, plans, complaints, or say 'Help me ambulance' in any language…",
      send_btn: "Send",
      profile_card_title: "Your Profile & Account",
      outstanding_bill: "Outstanding Bill",
      open_complaints: "Open Complaints",
      data_usage: "Data Usage",
      pipeline_title: "Live Pipeline Trace",
      sos_title: "🚨 Multilingual Emergency SOS & Community Help Hub",
      sos_sub: "Designed to help travelers, elderly citizens, migrant workers, and communities overcome language barriers during urgent situations.",
      sos_trigger_btn: "🚨 Trigger Emergency SOS Alert & Speak Aloud",
      langs_title: "🌍 Universal World Languages Directory",
      plans_title: "Customer Account & Telecom Catalog",
      agents_title: "Human-Agent Handover Console",
      modules_title: "3 Clean Core Modules & Output Folders",
      switch_toast: "Language changed to",
      page_title: "VoxTel Global — Multilingual Telecom Voice Care AI (8 Core + ISO Translation)",
      tr_title: "Speak in one language. Hear it instantly in another.",
      tr_sub: "Pick your source & target language from 7,923 ISO 639-3 languages powered by Gemini LLM, tap the mic or type, and listen to natural voice output.",
      tr_autospeak: "🔊 Auto-Speak Target",
      tr_source_ph: "Tap the mic button below and speak, or type here in any language…",
      tr_output_ph: "Your translated text & voice output will appear here instantly…",
      tr_speak_src: "Speak Source Language",
      tr_clear: "Clear",
      tr_translate_btn: "Translate →",
      tr_speak_out: "🔊 Speak Translation",
      tr_copy: "Copy",
      tr_history_title: "Live Translation History",
    },
    "hi-IN": {
      detect_banner_title: "चरण 1 · अपनी भाषा पहचानने के लिए बोलें या लिखें",
      detect_banner_placeholder: "अपनी भाषा में कुछ भी बोलें या लिखें (जैसे नमस्ते, मेरा बिल, मदद)…",
      detect_btn: "पहचानें",
      hero_title_pre: "एक वॉइस असिस्टेंट। भाषा की बाधा दूर करें",
      hero_title_num: "7,923 भाषाओं में।",
      hero_desc: "वरिष्ठ नागरिकों, प्रवासी श्रमिकों, ग्रामीण समुदायों और यात्रियों को अपनी भाषा में आसानी से बात करने और तुरंत आपातकालीन SOS सहायता पाने में मदद करता है।",
      hero_sos_btn: "🚨 तुरंत आपातकालीन मदद चाहिए? SOS हब खोलें",
      tab_login: "लॉग इन",
      tab_signup: "नया खाता बनाएं",
      login_heading: "वापसी पर स्वागत है!",
      signup_heading: "अपना वॉक्सटेल खाता बनाएं",
      auth_sub: "अपने बहुभाषी वॉइस असिस्टेंट, आपातकालीन संपर्कों और खाते का उपयोग करने के लिए साइन इन करें।",
      google_btn: "Google से जारी रखें",
      or_email: "या इसके साथ जारी रखें",
      lbl_your_name: "आपका नाम",
      lbl_full_name: "पूरा नाम",
      lbl_email: "ईमेल पता",
      lbl_password: "पासवर्ड",
      lbl_phone: "फ़ोन (वैकल्पिक)",
      lbl_pref_lang: "पसंदीदा भाषा",
      login_submit: "वॉक्सटेल में लॉग इन करें",
      signup_submit: "निःशुल्क खाता बनाएं",
      demo_btn: "तुरंत डेमो मोड चलाएं",
      demo_name_ph: "डेमो के लिए आपका नाम",
      nav_voice: "वॉइस",
      nav_sos: "SOS मदद",
      nav_langs: "7,923 भाषाएँ",
      nav_plans: "प्लान",
      nav_agents: "एजेंट",
      nav_modules: "मॉड्यूल (3)",
      nav_compare: "तुलना",
      exit_btn: "बाहर",
      voice_heading: "अपनी भाषा में स्वाभाविक रूप से बोलें",
      voice_caption: "8 न्यूरल वॉइस, हिंग्लिश/कोड-मिक्स्ड भाषण, 7,923 भाषाएँ और ऑटो SOS आपातकालीन पहचान।",
      voice_on: "🔊 आवाज़ चालू",
      voice_off: "🔇 आवाज़ बंद",
      new_chat: "नई चैट",
      chat_ph: "बिल, प्लान, शिकायत या किसी भी भाषा में 'एम्बुलेंस मदद' पूछें…",
      send_btn: "भेजें",
      profile_card_title: "आपकी प्रोफ़ाइल और खाता",
      outstanding_bill: "बकाया बिल",
      open_complaints: "खुली शिकायतें",
      data_usage: "डेटा उपयोग",
      pipeline_title: "लाइव पाइपलाइन ट्रेस",
      sos_title: "🚨 बहुभाषी आपातकालीन SOS एवं सहायता केंद्र",
      sos_sub: "आपातकालीन स्थिति में भाषा की बाधा दूर कर यात्रियों, बुजुर्गों और नागरिकों की तुरंत मदद करने के लिए।",
      sos_trigger_btn: "🚨 आपातकालीन SOS अलर्ट भेजें और बोलकर सुनाएं",
      langs_title: "🌍 विश्व की 7,923 भाषाओं की निर्देशिका",
      plans_title: "ग्राहक खाता और टेलीकॉम पैकेज",
      agents_title: "मानव-एजेंट हैंडओवर कंसोल",
      modules_title: "3 मुख्य मॉड्यूल और आउटपुट फ़ोल्डर",
      switch_toast: "वेबसाइट की भाषा बदलकर हुई:",
    },
    "ta-IN": {
      detect_banner_title: "படி 1 · உங்கள் மொழியை அறிய பேசவும் அல்லது தட்டச்சு செய்யவும்",
      detect_banner_placeholder: "உங்கள் மொழியில் பேசவும் அல்லது எழுதவும் (எ.கா. வணக்கம், பில், உதவி)…",
      detect_btn: "கண்டறி",
      hero_title_pre: "ஒரே குரல் உதவியாளர். தடைகளை உடைக்கிறோம்",
      hero_title_num: "7,923 மொழிகளில்.",
      hero_desc: "முதியவர்கள், புலம்பெயர் தொழிலாளர்கள், கிராமப்புற மக்கள் மற்றும் பயணிகள் எளிதில் பேசவும் அவசர SOS உதவி பெறவும் உருவாக்கப்பட்டது.",
      hero_sos_btn: "🚨 உடனடி அவசர உதவி வேண்டுமா? SOS மையத்தை திறக்கவும்",
      tab_login: "உள்நுழைக",
      tab_signup: "கணக்கு உருவாக்கு",
      login_heading: "மீண்டும் வருக!",
      signup_heading: "உங்கள் VoxTel கணக்கை உருவாக்கவும்",
      auth_sub: "உங்கள் பன்மொழி குரல் உதவியாளர் மற்றும் அவசர உதவி சேவையை அணுக உள்நுழையவும்.",
      google_btn: "Google மூலம் தொடரவும்",
      or_email: "அல்லது தொடரவும்",
      lbl_your_name: "உங்கள் பெயர்",
      lbl_full_name: "முழுப் பெயர்",
      lbl_email: "மின்னஞ்சல் முகவரி",
      lbl_password: "கடவுச்சொல்",
      lbl_phone: "தொலைபேசி (விருப்பம்)",
      lbl_pref_lang: "விருப்ப மொழி",
      login_submit: "VoxTel-இல் உள்நுழைக",
      signup_submit: "இலவச கணக்கை உருவாக்கு",
      demo_btn: "உடனடி டெமோ முறை",
      demo_name_ph: "டெமோவிற்கு உங்கள் பெயர்",
      nav_voice: "குரல்",
      nav_sos: "SOS உதவி",
      nav_langs: "7,923 மொழிகள்",
      nav_plans: "திட்டங்கள்",
      nav_agents: "முகவர்கள்",
      nav_modules: "தொகுதிகள் (3)",
      nav_compare: "ஒப்பீடு",
      exit_btn: "வெளியேறு",
      voice_heading: "உங்கள் மொழியில் இயல்பாகப் பேசுங்கள்",
      voice_caption: "8 குரல்கள், 7,923 ISO 639-3 மொழிகள் மற்றும் தானியங்கி அவசர SOS கண்டறிதல்.",
      voice_on: "🔊 குரல் இயக்கம்",
      voice_off: "🔇 குரல் நிறுத்தம்",
      new_chat: "புதிய உரையாடல்",
      chat_ph: "பில், திட்டங்கள், புகார் அல்லது 'ஆம்புலன்ஸ் உதவி' என கேட்கவும்…",
      send_btn: "அனுப்பு",
      profile_card_title: "உங்கள் சுயவிவரம் & கணக்கு",
      outstanding_bill: "நிலுவை பில்",
      open_complaints: "திறந்த புகார்கள்",
      data_usage: "டேட்டா பயன்பாடு",
      pipeline_title: "நேரடி செயல்படுத்தல் விவரம்",
      sos_title: "🚨 பன்மொழி அவசர SOS உதவி மையம்",
      sos_sub: "அவசர நேரங்களில் மொழித் தடையை நீக்கி உடனடி உதவி வழங்க வடிவமைக்கப்பட்டுள்ளது.",
      sos_trigger_btn: "🚨 அவசர SOS எச்சரிக்கை அனுப்பி ஒலிக்கவும்",
      langs_title: "🌍 உலக மொழிகள் பட்டியல் (7,923)",
      plans_title: "வாடிக்கையாளர் கணக்கு & திட்டங்கள்",
      agents_title: "மனித முகவர் கட்டுப்பாட்டு மையம்",
      modules_title: "3 முக்கிய தொகுதிகள் & வெளியீட்டு கோப்புறைகள்",
      switch_toast: "மொழி மாற்றப்பட்டது:",
    },
    "te-IN": {
      detect_banner_title: "దశ 1 · మీ భాషను గుర్తించడానికి మాట్లాడండి లేదా టైప్ చేయండి",
      detect_banner_placeholder: "మీ భాషలో మాట్లాడండి లేదా రాయండి (ఉదా: నమస్కారం, బిల్లు, సహాయం)…",
      detect_btn: "గుర్తించు",
      hero_title_pre: "ఒకే వాయిస్ అసిస్టెంట్. హద్దులను చెరిపేస్తోంది",
      hero_title_num: "7,923 భాషల్లో.",
      hero_desc: "వృద్ధులు, వలస కార్మికులు, గ్రామీణ ప్రజలు మరియు ప్రయాణికులు తమ భాషలో సులభంగా మాట్లాడి తక్షణ SOS సహాయం పొందడానికి.",
      hero_sos_btn: "🚨 అత్యవసర సహాయం కావాలా? SOS హబ్ తెరవండి",
      tab_login: "లాగిన్",
      tab_signup: "ఖాతా సృష్టించు",
      login_heading: "తిరిగి స్వాగతం!",
      signup_heading: "మీ VoxTel ఖాతాను సృష్టించండి",
      auth_sub: "మీ బహుభాషా వాయిస్ అసిస్టెంట్ మరియు SOS సేవలను ఉపయోగించడానికి సైన్ ఇన్ చేయండి.",
      google_btn: "Google తో కొనసాగండి",
      or_email: "లేదా దీనితో కొనసాగండి",
      lbl_your_name: "మీ పేరు",
      lbl_full_name: "పూర్తి పేరు",
      lbl_email: "ఇమెయిల్ చిరునామా",
      lbl_password: "పాస్‌వర్డ్",
      lbl_phone: "ఫోన్ (ఐచ్ఛికం)",
      lbl_pref_lang: "ఇష్టమైన భాష",
      login_submit: "VoxTel లో లాగిన్ చేయండి",
      signup_submit: "ఉచిత ఖాతా సృష్టించండి",
      demo_btn: "వెంటనే డెమో ప్రారంభించండి",
      demo_name_ph: "డెమో కోసం మీ పేరు",
      nav_voice: "వాయిస్",
      nav_sos: "SOS సహాయం",
      nav_langs: "7,923 భాషలు",
      nav_plans: "ప్లాన్లు",
      nav_agents: "ఏజెంట్లు",
      nav_modules: "మాడ్యూల్స్ (3)",
      nav_compare: "పోలిక",
      exit_btn: "బయటకు",
      voice_heading: "మీ భాషలో సహజంగా మాట్లాడండి",
      voice_caption: "8 న్యూరల్ వాయిస్‌లు, 7,923 భాషలు మరియు ఆటో SOS గుర్తింపు.",
      voice_on: "🔊 వాయిస్ ఆన్",
      voice_off: "🔇 వాయిస్ ఆఫ్",
      new_chat: "కొత్త చాట్",
      chat_ph: "బిల్లు, ప్లాన్లు, ఫిర్యాదు లేదా అత్యవసర సహాయం అడగండి…",
      send_btn: "పంపు",
      profile_card_title: "మీ ప్రొఫైల్ & ఖాతా",
      outstanding_bill: "బాకీ బిల్లు",
      open_complaints: "ఫిర్యాదులు",
      data_usage: "డేటా వినియోగం",
      pipeline_title: "లైవ్ పైప్‌లైన్ ట్రేస్",
      sos_title: "🚨 బహుభాషా అత్యవసర SOS సహాయ కేంద్రం",
      sos_sub: "అత్యవసర సమయాల్లో భాషా అడ్డంకులను తొలగించి తక్షణ సహాయం అందిస్తుంది.",
      sos_trigger_btn: "🚨 SOS అలర్ట్ పంపి బిగ్గరగా చదవండి",
      langs_title: "🌍 ప్రపంచ భాషల డైరెక్టరీ (7,923)",
      plans_title: "కస్టమర్ ఖాతా & ప్లాన్లు",
      agents_title: "మానవ ఏజెంట్ కన్సోల్",
      modules_title: "3 ప్రధాన మాడ్యూల్స్ & అవుట్‌పుట్ ఫోల్డర్లు",
      switch_toast: "భాష మార్చబడింది:",
    },
    "kn-IN": {
      detect_banner_title: "ಹಂತ 1 · ನಿಮ್ಮ ಭಾಷೆಯನ್ನು ಗುರುತಿಸಲು ಮಾತನಾಡಿ ಅಥವಾ ಟೈಪ್ ಮಾಡಿ",
      detect_banner_placeholder: "ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡಿ ಅಥವಾ ಬರೆಯಿರಿ (ಉದಾ: ನಮಸ್ಕಾರ, ಬಿಲ್)…",
      detect_btn: "ಗುರುತಿಸಿ",
      hero_title_pre: "ಒಂದೇ ಧ್ವನಿ ಸಹಾಯಕ. ಭಾಷಾ ಅಡೆತಡೆಗಳನ್ನು ದಾಟುತ್ತಾ",
      hero_title_num: "7,923 ಭಾಷೆಗಳಲ್ಲಿ.",
      hero_desc: "ಹಿರಿಯ ನಾಗರಿಕರು, ಕಾರ್ಮಿಕರು ಮತ್ತು ಪ್ರಯಾಣಿಕರಿಗೆ ತಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಸುಲಭವಾಗಿ ಸಂವಹನ ನಡೆಸಿ ತುರ್ತು SOS ಸಹಾಯ ಪಡೆಯಲು.",
      hero_sos_btn: "🚨 ತುರ್ತು ಸಹಾಯ ಬೇಕೇ? SOS ಕೇಂದ್ರ ತೆರೆಯಿರಿ",
      tab_login: "ಲಾಗಿನ್",
      tab_signup: "ಖಾತೆ ತೆರೆಯಿರಿ",
      login_heading: "ಮರಳಿ ಸ್ವಾಗತ!",
      signup_heading: "ನಿಮ್ಮ VoxTel ಖಾತೆ ರಚಿಸಿ",
      auth_sub: "ನಿಮ್ಮ ಬಹುಭಾಷಾ ಧ್ವನಿ ಸಹಾಯಕವನ್ನು ಬಳಸಲು ಸೈನ್ ಇನ್ ಮಾಡಿ.",
      google_btn: "Google ಮೂಲಕ ಮುಂದುವರಿಯಿರಿ",
      or_email: "ಅಥವಾ ಮುಂದುವರಿಸಿ",
      lbl_your_name: "ನಿಮ್ಮ ಹೆಸರು",
      lbl_full_name: "ಪೂರ್ಣ ಹೆಸರು",
      lbl_email: "ಇಮೇಲ್ ವಿಳಾಸ",
      lbl_password: "ಪಾಸ್‌ವರ್ಡ್",
      lbl_phone: "ಫೋನ್ (ಐಚ್ಛಿಕ)",
      lbl_pref_lang: "ಆದ್ಯತೆಯ ಭಾಷೆ",
      login_submit: "VoxTel ಗೆ ಲಾಗಿನ್ ಆಗಿ",
      signup_submit: "ಉಚಿತ ಖಾತೆ ತೆರೆಯಿರಿ",
      demo_btn: "ತಕ್ಷಣ ಡೆಮೊ ಪ್ರಯತ್ನಿಸಿ",
      demo_name_ph: "ಡೆಮೊಗಾಗಿ ನಿಮ್ಮ ಹೆಸರು",
      nav_voice: "ಧ್ವನಿ",
      nav_sos: "SOS ಸಹಾಯ",
      nav_langs: "7,923 ಭಾಷೆ",
      nav_plans: "ಪ್ಲಾನ್ಸ್",
      nav_agents: "ಏಜೆಂಟ್ಸ್",
      nav_modules: "ಮಾಡ್ಯೂಲ್ (3)",
      nav_compare: "ಹೋಲಿಕೆ",
      exit_btn: "ನಿರ್ಗಮಿಸಿ",
      voice_heading: "ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಸಹಜವಾಗಿ ಮಾತನಾಡಿ",
      voice_caption: "8 ಧ್ವನಿಗಳು, 7,923 ಭಾಷೆಗಳು ಮತ್ತು ತುರ್ತು SOS ಪತ್ತೆ.",
      voice_on: "🔊 ಧ್ವನಿ ಆನ್",
      voice_off: "🔇 ಧ್ವನಿ ಆಫ್",
      new_chat: "ಹೊಸ ಚಾಟ್",
      chat_ph: "ಬಿಲ್, ಪ್ಲಾನ್, ದೂರು ಅಥವಾ ತುರ್ತು ಸಹಾಯ ಕೇಳಿ…",
      send_btn: "ಕಳುಹಿಸಿ",
      profile_card_title: "ನಿಮ್ಮ ಪ್ರೊಫೈಲ್ & ಖಾತೆ",
      outstanding_bill: "ಬಾಕಿ ಬಿಲ್",
      open_complaints: "ದೂರುಗಳು",
      data_usage: "ಡೇಟಾ ಬಳಕೆ",
      pipeline_title: "ಲೈವ್ ಪೈಪ್‌ಲೈನ್ ಟ್ರೇಸ್",
      sos_title: "🚨 ಬಹುಭಾಷಾ ತುರ್ತು SOS ಸಹಾಯ ಕೇಂದ್ರ",
      sos_sub: "ತುರ್ತು ಸಂದರ್ಭಗಳಲ್ಲಿ ಭಾಷಾ ಅಡೆತಡೆಗಳನ್ನು ದಾಟಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
      sos_trigger_btn: "🚨 SOS ಎಚ್ಚರಿಕೆ ಕಳುಹಿಸಿ ಮತ್ತು ಧ್ವನಿಸಿ",
      langs_title: "🌍 ವಿಶ್ವ ಭಾಷೆಗಳ ಪಟ್ಟಿ (7,923)",
      plans_title: "ಗ್ರಾಹಕ ಖಾತೆ & ಪ್ಲಾನ್ಸ್",
      agents_title: "ಏಜೆಂಟ್ ಕನ್ಸೋಲ್",
      modules_title: "3 ಮುಖ್ಯ ಮಾಡ್ಯೂಲ್ಸ್ & ಔಟ್‌ಪುಟ್ ಫೋಲ್ಡರ್",
      switch_toast: "ಭಾಷೆ ಬದಲಾಗಿದೆ:",
    },
    "bn-IN": {
      detect_banner_title: "ধাপ ১ · আপনার ভাষা শনাক্ত করতে বলুন বা লিখুন",
      detect_banner_placeholder: "আপনার ভাষায় কিছু বলুন বা লিখুন (যেমন নমস্কার, বিল, সাহায্য)…",
      detect_btn: "শনাক্ত করুন",
      hero_title_pre: "একটি ভয়েস অ্যাসিস্ট্যান্ট। বাধা পেরিয়ে",
      hero_title_num: "7,923 ভাষায়।",
      hero_desc: "বয়স্ক নাগরিক, পরিযায়ী কর্মী ও ভ্রমণকারীদের নিজের ভাষায় কথা বলতে ও তাৎক্ষণিক জরুরি SOS সাহায্য পেতে সহায়তা করে।",
      hero_sos_btn: "🚨 জরুরি সাহায্য দরকার? SOS হাব খুলুন",
      tab_login: "লগ ইন",
      tab_signup: "অ্যাকাউন্ট খুলুন",
      login_heading: "আবার স্বাগতম!",
      signup_heading: "আপনার VoxTel অ্যাকাউন্ট তৈরি করুন",
      auth_sub: "আপনার বহুভাষিক ভয়েস অ্যাসিস্ট্যান্ট ব্যবহার করতে সাইন ইন করুন।",
      google_btn: "Google দিয়ে চালিয়ে যান",
      or_email: "অথবা চালিয়ে যান",
      lbl_your_name: "আপনার নাম",
      lbl_full_name: "পূর্ণ নাম",
      lbl_email: "ইমেইল ঠিকানা",
      lbl_password: "পাসওয়ার্ড",
      lbl_phone: "ফোন (ঐচ্ছিক)",
      lbl_pref_lang: "পছন্দের ভাষা",
      login_submit: "VoxTel-এ লগ ইন করুন",
      signup_submit: "বিনামূল্যে অ্যাকাউন্ট খুলুন",
      demo_btn: "এখনই ডেমো চালান",
      demo_name_ph: "ডেমোর জন্য আপনার নাম",
      nav_voice: "ভয়েস",
      nav_sos: "SOS",
      nav_langs: "7,923 ভাষা",
      nav_plans: "প্ল্যান",
      nav_agents: "এজেন্ট",
      nav_modules: "মডিউল (3)",
      nav_compare: "তুলনা",
      exit_btn: "প্রস্থান",
      voice_heading: "আপনার ভাষায় স্বাভাবিকভাবে বলুন",
      voice_caption: "8টি নিউরাল ভয়েস, 7,923 ভাষা ও অটো SOS শনাক্তকরণ।",
      voice_on: "🔊 ভয়েস চালু",
      voice_off: "🔇 ভয়েস বন্ধ",
      new_chat: "নতুন চ্যাট",
      chat_ph: "বিল, প্ল্যান, অভিযোগ বা জরুরি সাহায্য জিজ্ঞাসা করুন…",
      send_btn: "পাঠান",
      profile_card_title: "আপনার প্রোফাইল ও অ্যাকাউন্ট",
      outstanding_bill: "বকেয়া বিল",
      open_complaints: "অভিযোগ",
      data_usage: "ডেটা ব্যবহার",
      pipeline_title: "লাইভ পাইপলাইন ট্রেস",
      sos_title: "🚨 বহুভাষিক জরুরি SOS সাহায্য কেন্দ্র",
      sos_sub: "জরুরি মুহূর্তে ভাষার বাধা দূর করে দ্রুত সহায়তা দেয়।",
      sos_trigger_btn: "🚨 SOS সতর্কতা পাঠান ও জোরে বলুন",
      langs_title: "🌍 বিশ্ব ভাষার তালিকা (7,923)",
      plans_title: "গ্রাহক অ্যাকাউন্ট ও প্ল্যান",
      agents_title: "হিউম্যান এজেন্ট কনসোল",
      modules_title: "৩টি মূল মডিউল ও আউটপুট ফোল্ডার",
      switch_toast: "ভাষা পরিবর্তিত হয়েছে:",
    },
    "es-ES": {
      detect_banner_title: "Paso 1 · Habla o escribe para detectar tu idioma",
      detect_banner_placeholder: "Habla o escribe algo en tu idioma (ej. Hola, factura, ayuda)…",
      detect_btn: "Detectar",
      hero_title_pre: "Un asistente de voz. Sin barreras en",
      hero_title_num: "7,923 idiomas.",
      hero_desc: "Ayudando a personas mayores, trabajadores migrantes, comunidades rurales y viajeros a comunicarse por voz y recibir ayuda SOS inmediata.",
      hero_sos_btn: "🚨 ¿Necesitas ayuda urgente? Abrir Centro SOS",
      tab_login: "Iniciar sesión",
      tab_signup: "Crear cuenta",
      login_heading: "¡Bienvenido de nuevo!",
      signup_heading: "Crea tu cuenta VoxTel",
      auth_sub: "Inicia sesión para usar tu asistente de voz multilingüe y ayuda de emergencia.",
      google_btn: "Continuar con Google",
      or_email: "o continúa con",
      lbl_your_name: "Tu nombre",
      lbl_full_name: "Nombre completo",
      lbl_email: "Correo electrónico",
      lbl_password: "Contraseña",
      lbl_phone: "Teléfono (opcional)",
      lbl_pref_lang: "Idioma preferido",
      login_submit: "Entrar en VoxTel",
      signup_submit: "Crear cuenta gratis",
      demo_btn: "Probar modo demo ahora",
      demo_name_ph: "Tu nombre para la demo",
      nav_voice: "Voz",
      nav_sos: "SOS",
      nav_langs: "7,923 Idiomas",
      nav_plans: "Planes",
      nav_agents: "Agentes",
      nav_modules: "Módulos (3)",
      nav_compare: "Comparar",
      exit_btn: "Salir",
      voice_heading: "Habla naturalmente en tu idioma",
      voice_caption: "8 voces neuronales, 7,923 idiomas ISO 639-3 y detección automática SOS.",
      voice_on: "🔊 Voz Activa",
      voice_off: "🔇 Voz Off",
      new_chat: "Nuevo chat",
      chat_ph: "Pregunta por facturas, planes, quejas o 'ayuda ambulancia'…",
      send_btn: "Enviar",
      profile_card_title: "Tu perfil y cuenta",
      outstanding_bill: "Factura pendiente",
      open_complaints: "Quejas abiertas",
      data_usage: "Uso de datos",
      pipeline_title: "Traza en vivo",
      sos_title: "🚨 Centro de Emergencia SOS Multilingüe",
      sos_sub: "Supera las barreras del idioma en situaciones urgentes.",
      sos_trigger_btn: "🚨 Enviar Alerta SOS y Hablar en Voz Alta",
      langs_title: "🌍 Directorio Mundial de Idiomas (7,923)",
      plans_title: "Cuenta y Catálogo de Planes",
      agents_title: "Consola de Agentes Humanos",
      modules_title: "3 Módulos y Carpetas de Salida",
      switch_toast: "Idioma cambiado a:",
    },
    "fr-FR": {
      detect_banner_title: "Étape 1 · Parlez ou écrivez pour détecter votre langue",
      detect_banner_placeholder: "Parlez ou écrivez dans votre langue (ex. Bonjour, facture, aide)…",
      detect_btn: "Détecter",
      hero_title_pre: "Un assistant vocal. Sans barrières dans",
      hero_title_num: "7 923 langues.",
      hero_desc: "Aider les personnes âgées, les travailleurs migrants et les voyageurs à communiquer par la voix et obtenir une aide SOS immédiate.",
      hero_sos_btn: "🚨 Besoin d'aide urgente ? Ouvrir le centre SOS",
      tab_login: "Connexion",
      tab_signup: "Créer un compte",
      login_heading: "Bon retour !",
      signup_heading: "Créez votre compte VoxTel",
      auth_sub: "Connectez-vous pour accéder à votre assistant vocal multilingue et au centre SOS.",
      google_btn: "Continuer avec Google",
      or_email: "ou continuer avec",
      lbl_your_name: "Votre nom",
      lbl_full_name: "Nom complet",
      lbl_email: "Adresse e-mail",
      lbl_password: "Mot de passe",
      lbl_phone: "Téléphone (optionnel)",
      lbl_pref_lang: "Langue préférée",
      login_submit: "Se connecter à VoxTel",
      signup_submit: "Créer un compte gratuit",
      demo_btn: "Essayer le mode démo",
      demo_name_ph: "Votre nom pour la démo",
      nav_voice: "Voix",
      nav_sos: "SOS",
      nav_langs: "7 923 Langues",
      nav_plans: "Forfaits",
      nav_agents: "Agents",
      nav_modules: "Modules (3)",
      nav_compare: "Comparer",
      exit_btn: "Quitter",
      voice_heading: "Parlez naturellement dans votre langue",
      voice_caption: "8 voix neuronales, 7 923 langues ISO 639-3 et détection SOS automatique.",
      voice_on: "🔊 Voix Active",
      voice_off: "🔇 Voix Off",
      new_chat: "Nouveau chat",
      chat_ph: "Demandez une facture, un forfait, une plainte ou une urgence…",
      send_btn: "Envoyer",
      profile_card_title: "Votre profil et compte",
      outstanding_bill: "Facture due",
      open_complaints: "Plaintes ouvertes",
      data_usage: "Données utilisées",
      pipeline_title: "Trace en direct",
      sos_title: "🚨 Centre d'Urgence SOS Multilingue",
      sos_sub: "Brise les barrières linguistiques lors des situations urgentes.",
      sos_trigger_btn: "🚨 Envoyer Alerte SOS et Parler",
      langs_title: "🌍 Répertoire Mondial des Langues (7 923)",
      plans_title: "Compte Client & Forfaits",
      agents_title: "Console Agents Humains",
      modules_title: "3 Modules & Dossiers de Sortie",
      switch_toast: "Langue changée en :",
    },
  };

  function getSavedLang() {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || "null"); }
    catch (_) { return null; }
  }

  function saveLang(code, name) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ code, name })); }
    catch (_) {}
  }

  let activeBundle = DICT["en-IN"];

  function syncUrlLang(code) {
    try {
      const url = new URL(window.location.href);
      if (url.searchParams.has("oauth_token") || url.searchParams.has("auth_error")) return;
      if (code && code !== "auto") url.searchParams.set("lang", code);
      else url.searchParams.delete("lang");
      window.history.replaceState({}, "", url.pathname + url.search + url.hash);
    } catch (_) {}
  }

  function applyBundle(bundle, code) {
    activeBundle = { ...DICT["en-IN"], ...(bundle || {}) };
    const short = (code || "en").split("-")[0].toLowerCase();
    document.documentElement.lang = short;
    document.documentElement.dir = RTL_PREFIXES.includes(short) ? "rtl" : "ltr";
    if (activeBundle.page_title) document.title = activeBundle.page_title;

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (activeBundle[k]) el.textContent = activeBundle[k];
    });
    document.querySelectorAll("[data-i18n-ph]").forEach((el) => {
      const k = el.getAttribute("data-i18n-ph");
      if (activeBundle[k]) el.setAttribute("placeholder", activeBundle[k]);
    });
  }

  function getString(key, fallback = "") {
    return activeBundle[key] || DICT["en-IN"][key] || fallback;
  }

  async function detectBrowserLanguage() {
    // 1. Server-side HTTP Accept-Language header detection (pattern from NiceGUI discussion #5840)
    try {
      const res = await window.VoxTelAPI.request("/api/languages/detect-browser");
      if (res?.language_code) return res;
    } catch (_) {}
    // 2. Client navigator.languages fallback
    const navTag = (navigator.languages && navigator.languages[0]) || navigator.language || "en-IN";
    return { language_code: navTag, language_name: navTag, method: "navigator_language" };
  }

  async function applyLanguage(code, displayName, opts = {}) {
    const normalized = code || "en-IN";
    const short = normalized.split("-")[0].toLowerCase();
    const shouldSyncUrl = opts.syncUrl !== false;

    // Direct instant Tier-1 dictionary lookup (only skip live LLM when dictionary covers full key set)
    const exactMatch = DICT[normalized] || Object.entries(DICT).find(([k]) => k.startsWith(short + "-"))?.[1];
    if (exactMatch && !opts.forceLlm) {
      applyBundle(exactMatch, normalized);
      saveLang(normalized, displayName || normalized);
      if (shouldSyncUrl) syncUrlLang(normalized);
      return { translated: true, source: "native_dict", strings: exactMatch };
    }

    if (cache[normalized] && !opts.forceLlm) {
      applyBundle(cache[normalized], normalized);
      saveLang(normalized, displayName || normalized);
      if (shouldSyncUrl) syncUrlLang(normalized);
      return { translated: true, source: "cache", strings: cache[normalized] };
    }

    // Fallback to Gemini LLM structured UI translation + persistent server locale JSON cache (all 7,923 languages)
    try {
      const res = await window.VoxTelAPI.request("/api/languages/translate-ui", {
        method: "POST",
        body: JSON.stringify({
          target_code: normalized,
          strings: DICT["en-IN"],
          force_refresh: Boolean(opts.forceLlm),
        }),
      });
      if (res.translated && res.strings) {
        cache[normalized] = res.strings;
        applyBundle(res.strings, normalized);
        saveLang(normalized, displayName || normalized);
        if (shouldSyncUrl) syncUrlLang(normalized);
        return { translated: true, source: res.engine || "live_translate", cached: res.cached, strings: res.strings };
      }
    } catch (_) {}

    // Keep clean English UI while setting ISO 639-3 code on document & assistant
    applyBundle(DICT["en-IN"], normalized);
    saveLang(normalized, displayName || normalized);
    if (shouldSyncUrl) syncUrlLang(normalized);
    return { translated: false, source: "english_fallback", strings: DICT["en-IN"] };
  }

  return { DICT, applyLanguage, getSavedLang, saveLang, getString, detectBrowserLanguage, syncUrlLang };
})();
