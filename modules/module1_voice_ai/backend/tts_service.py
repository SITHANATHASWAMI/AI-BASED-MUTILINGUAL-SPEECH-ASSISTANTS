"""Module 6: Multilingual Speech Synthesis (Edge Neural TTS + gTTS fallback) storing audio in output/."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir, settings, write_module_output
from modules.module1_voice_ai.backend.voice_catalog import get_voice_profile


async def _edge_tts_save(text: str, voice: str, output_file: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(str(output_file))


class SpeechSynthesisService:
    """Synthesizes natural spoken responses and saves MP3 files into module1_voice_ai/output/audio/."""

    def __init__(self) -> None:
        self.out_dir = get_module_output_dir("module1_voice_ai")
        self.audio_dir = self.out_dir / "audio"
        self.audio_dir.mkdir(parents=True, exist_ok=True)

    def synthesize(self, text: str, language_code: str, trace_id: str) -> Dict[str, Any]:
        profile = get_voice_profile(language_code)
        # Allow any Tier 2 alpha-2 / alpha-3 ISO 639-3 language for gTTS fallback
        raw_short = (language_code or "en").split("-")[0].lower()
        if language_code not in ("en-IN", "en-US", "hi-IN", "ta-IN", "te-IN", "kn-IN", "bn-IN", "es-ES", "fr-FR"):
            try:
                import pycountry

                if len(raw_short) == 3:
                    match = pycountry.languages.get(alpha_3=raw_short)
                    if match and getattr(match, "alpha_2", None):
                        raw_short = match.alpha_2
            except Exception:
                pass
            if len(raw_short) == 2:
                profile["gtts_lang"] = raw_short
                profile["language_code"] = language_code
        filename = f"tts_{trace_id}.mp3"
        output_file = self.audio_dir / filename
        public_url = f"/outputs/tts/{filename}"

        if not settings.tts_enabled or not text.strip():
            payload = {
                "trace_id": trace_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "success": False,
                "provider": "disabled",
                "voice": profile["edge_voice"],
                "language_code": profile["language_code"],
                "audio_url": None,
                "audio_file": None,
            }
            write_module_output("module1_voice_ai", f"metadata/tts_{trace_id}.json", payload)
            return payload

        provider_used = "none"
        error_msg = None
        success = False

        # Primary: Microsoft Edge Neural TTS
        if settings.tts_provider in {"edge", "auto"}:
            try:
                # Run cleanly whether inside an active event loop or sync thread
                try:
                    asyncio.get_running_loop()
                    import concurrent.futures

                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        pool.submit(
                            lambda: asyncio.run(_edge_tts_save(text, profile["edge_voice"], output_file))
                        ).result(timeout=20)
                except RuntimeError:
                    asyncio.run(_edge_tts_save(text, profile["edge_voice"], output_file))

                if output_file.exists() and output_file.stat().st_size > 200:
                    provider_used = "edge-tts"
                    success = True
            except Exception as exc:
                error_msg = f"edge-tts failed: {exc}"

        # Fallback: gTTS
        if not success:
            try:
                from gtts import gTTS

                tts = gTTS(text=text, lang=profile["gtts_lang"])
                tts.save(str(output_file))
                if output_file.exists() and output_file.stat().st_size > 200:
                    provider_used = "gTTS"
                    success = True
                    error_msg = None
            except Exception as exc:
                error_msg = (error_msg + "; " if error_msg else "") + f"gTTS failed: {exc}"

        size_bytes = output_file.stat().st_size if success and output_file.exists() else 0
        payload = {
            "trace_id": trace_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "success": success,
            "provider": provider_used if success else "browser_webspeech_fallback",
            "voice": profile["edge_voice"],
            "language_code": profile["language_code"],
            "accent": profile["accent"],
            "text_length": len(text),
            "size_bytes": size_bytes,
            "audio_file": str(output_file) if success else None,
            "audio_url": public_url if success else None,
            "error": error_msg if not success else None,
        }
        artifact_path = write_module_output(
            "module1_voice_ai",
            f"metadata/tts_{trace_id}.json",
            payload,
        )
        payload["artifact_path"] = str(artifact_path)
        return payload


tts_service = SpeechSynthesisService()
