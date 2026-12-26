"""Module 2: Multilingual Speech Recognition (STT) service storing artifacts in output/."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from config.settings import get_module_output_dir, settings, write_module_output
from modules.module1_voice_ai.accent_normalizer import normalize_utterance


class SpeechRecognitionService:
    """Processes browser Web Speech transcripts and uploaded audio files."""

    def __init__(self) -> None:
        self.output_dir = get_module_output_dir("module1_voice_ai")
        self.audio_dir = self.output_dir / "audio"
        self.audio_dir.mkdir(parents=True, exist_ok=True)

    def process_transcript(
        self,
        raw_text: str,
        trace_id: str,
        source: str = "web_speech_api",
        language_hint: Optional[str] = None,
        stt_confidence: float = 0.92,
        audio_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Normalize a transcript (from browser STT or typed text) and save module output."""
        norm = normalize_utterance(raw_text)
        result = {
            "trace_id": trace_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "engine": source if source != "text_input" else "direct_text",
            "language_hint": language_hint,
            "stt_confidence": round(float(max(0.0, min(1.0, stt_confidence))), 4),
            "audio_file": audio_filename,
            "raw_text": norm["raw_text"],
            "normalized_text": norm["normalized_text"],
            "augmented_text": norm["augmented_text"],
            "semantic_hints": norm["semantic_hints"],
            "applied_rules": norm["applied_rules"],
        }
        artifact_path = write_module_output(
            "module1_voice_ai",
            f"transcripts/stt_{trace_id}.json",
            result,
        )
        result["artifact_path"] = str(artifact_path)
        return result

    def transcribe_audio_bytes(
        self,
        audio_bytes: bytes,
        original_filename: str = "recording.webm",
        language_hint: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Store uploaded audio in output/audio/ and transcribe via OpenAI Whisper when configured."""
        tid = trace_id or f"aud-{uuid.uuid4().hex[:10]}"
        suffix = Path(original_filename).suffix.lower() or ".webm"
        if suffix not in {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".flac"}:
            suffix = ".webm"
        saved_audio = self.audio_dir / f"{tid}{suffix}"
        saved_audio.write_bytes(audio_bytes)

        if not settings.openai_api_key:
            payload = {
                "trace_id": tid,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "success": False,
                "engine": "whisper_unconfigured",
                "audio_file": str(saved_audio),
                "size_bytes": len(audio_bytes),
                "language_hint": language_hint,
                "transcript": "",
                "message": (
                    "Audio clip saved to module1_voice_ai/output/audio/. "
                    "Add OPENAI_API_KEY in .env to enable server-side Whisper transcription, "
                    "or use live browser microphone recognition (Web Speech API)."
                ),
            }
            artifact = write_module_output(
                "module1_voice_ai", f"transcripts/stt_{tid}.json", payload
            )
            payload["artifact_path"] = str(artifact)
            return payload

        try:
            from openai import OpenAI

            client_kwargs: Dict[str, Any] = {"api_key": settings.openai_api_key}
            if settings.openai_base_url:
                client_kwargs["base_url"] = settings.openai_base_url
            client = OpenAI(**client_kwargs)

            with saved_audio.open("rb") as f:
                kwargs: Dict[str, Any] = {
                    "model": settings.openai_whisper_model,
                    "file": f,
                }
                if language_hint and language_hint != "auto":
                    kwargs["language"] = language_hint.split("-")[0]
                transcription = client.audio.transcriptions.create(**kwargs)

            text = getattr(transcription, "text", "").strip()
            processed = self.process_transcript(
                raw_text=text,
                trace_id=tid,
                source="openai_whisper",
                language_hint=language_hint,
                stt_confidence=0.93,
                audio_filename=str(saved_audio),
            )
            processed["success"] = True
            processed["transcript"] = processed["raw_text"]
            return processed
        except Exception as exc:
            payload = {
                "trace_id": tid,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "success": False,
                "engine": "openai_whisper_error",
                "audio_file": str(saved_audio),
                "error": str(exc),
                "transcript": "",
            }
            artifact = write_module_output(
                "module1_voice_ai", f"transcripts/stt_{tid}.json", payload
            )
            payload["artifact_path"] = str(artifact)
            return payload


stt_service = SpeechRecognitionService()
