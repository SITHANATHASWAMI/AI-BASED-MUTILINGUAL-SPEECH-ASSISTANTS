/* Voice controller: Web Speech API STT + audio playback with browser TTS fallback */
window.VoxTelVoice = (() => {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  let recognition = null;
  let isRecording = false;
  let currentAudio = null;

  function isSupported() {
    return Boolean(SpeechRec);
  }

  function startRecognition({ lang, onInterim, onFinal, onError, onEnd }) {
    if (!SpeechRec) {
      onError?.("Browser Speech Recognition is unavailable. Use Chrome/Edge or upload an audio file.");
      return false;
    }
    if (isRecording) {
      stopRecognition();
      return false;
    }
    recognition = new SpeechRec();
    recognition.lang = lang && lang !== "auto" ? lang : "en-IN";
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;

    let finalTranscript = "";
    let confidence = 0.92;

    recognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const res = event.results[i];
        if (res.isFinal) {
          finalTranscript += res[0].transcript;
          confidence = res[0].confidence || 0.92;
        } else {
          interim += res[0].transcript;
        }
      }
      if (interim) onInterim?.(interim);
    };

    recognition.onerror = (event) => {
      isRecording = false;
      onError?.(`Microphone error: ${event.error}`);
    };

    recognition.onend = () => {
      isRecording = false;
      onEnd?.();
      if (finalTranscript.trim()) {
        onFinal?.(finalTranscript.trim(), confidence);
      }
    };

    isRecording = true;
    recognition.start();
    return true;
  }

  function stopRecognition() {
    if (recognition && isRecording) {
      try { recognition.stop(); } catch (_) {}
    }
    isRecording = false;
  }

  function stopAudio() {
    if (currentAudio) {
      currentAudio.pause();
      currentAudio = null;
    }
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
  }

  function playReply(audioUrl, text, langCode) {
    stopAudio();
    if (audioUrl) {
      currentAudio = new Audio(audioUrl);
      currentAudio.play().catch(() => {
        speakFallback(text, langCode);
      });
      return;
    }
    speakFallback(text, langCode);
  }

  function speakFallback(text, langCode) {
    if (!window.speechSynthesis || !text) return;
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = langCode || "en-IN";
    utter.rate = 0.98;
    window.speechSynthesis.speak(utter);
  }

  return { isSupported, startRecognition, stopRecognition, playReply, stopAudio };
})();
