"""ElevenLabs Multilingual Text-to-Speech service with browser SpeechSynthesis fallback."""

from __future__ import annotations

import base64
import logging

import requests
from django.conf import settings

from ..languages import get_language_meta, normalize_language

logger = logging.getLogger(__name__)

ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
DEFAULT_MULTILINGUAL_MODEL = "eleven_multilingual_v2"


def synthesize_speech(text: str, language: str = "en") -> dict:
    """Synthesize spoken audio for an interview question in the selected language.

    Returns a JSON-serializable payload:
      - provider: "elevenlabs" | "browser"
      - audio_base64: base64-encoded MP3 string or None
      - content_type: "audio/mpeg" or None
      - fallback: True when client should use window.speechSynthesis
      - language: normalized language code ("en" | "hi" | "hinglish")
      - language_label: human-readable label
      - speech_locale: BCP-47 locale for TTS/STT ("en-IN" | "hi-IN")
      - model_id: ElevenLabs model id used when active
    """
    lang_code = normalize_language(language)
    meta = get_language_meta(lang_code)
    clean_text = (text or "").strip()
    api_key = getattr(settings, "ELEVENLABS_API_KEY", "").strip()

    configured_model = (
        getattr(settings, "ELEVENLABS_MODEL_ID", "").strip() or DEFAULT_MULTILINGUAL_MODEL
    )
    # Ensure Hindi / Hinglish always use the multilingual model when possible
    model_id = (
        DEFAULT_MULTILINGUAL_MODEL
        if lang_code in {"hi", "hinglish"} and "multilingual" not in configured_model
        else configured_model
    )

    fallback_payload = {
        "provider": "browser",
        "audio_base64": None,
        "content_type": None,
        "fallback": True,
        "language": lang_code,
        "language_label": meta["label"],
        "speech_locale": meta["speech_locale"],
        "model_id": model_id,
    }

    if not clean_text or not api_key:
        return fallback_payload

    voice_id = getattr(settings, "ELEVENLABS_VOICE_ID", "EXAVITQu4vr4xnSDxMaL").strip()
    url = f"{ELEVENLABS_API_BASE}/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": clean_text[:2500],
        "model_id": model_id,
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
        },
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=15)
        response.raise_for_status()
        audio_b64 = base64.b64encode(response.content).decode("ascii")
        return {
            "provider": "elevenlabs",
            "audio_base64": audio_b64,
            "content_type": "audio/mpeg",
            "fallback": False,
            "language": lang_code,
            "language_label": meta["label"],
            "speech_locale": meta["speech_locale"],
            "model_id": model_id,
        }
    except Exception as exc:  # pragma: no cover - external network call
        logger.warning(
            "ElevenLabs TTS failed (%s), falling back to browser SpeechSynthesis: %s",
            lang_code,
            exc,
        )
        return fallback_payload
