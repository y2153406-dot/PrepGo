"""Centralized multilingual configuration for PrepGo interviews.

Add a new entry to LANGUAGE_CONFIG to support additional interview languages
across models, AI prompts, ElevenLabs TTS, Web Speech STT, and templates.
"""

from __future__ import annotations

DEFAULT_LANGUAGE = "en"

LANGUAGE_CONFIG: dict[str, dict[str, str]] = {
    "en": {
        "code": "en",
        "label": "English",
        "native_label": "English",
        "short_label": "EN",
        "speech_locale": "en-IN",
        "prompt_instruction": (
            "Respond strictly in clear, professional, natural English suitable for "
            "college placement and software engineering interviews."
        ),
    },
    "hi": {
        "code": "hi",
        "label": "Hindi",
        "native_label": "हिन्दी (Hindi)",
        "short_label": "HI",
        "speech_locale": "hi-IN",
        "prompt_instruction": (
            "Respond strictly in natural, polite Hindi written in Devanagari script (देवनागरी). "
            "Keep standard software engineering terms (such as REST API, ForeignKey, SQL, JWT, "
            "Django, ORM, HashMap, latency, unit tests) natural and clear."
        ),
    },
    "hinglish": {
        "code": "hinglish",
        "label": "Hinglish",
        "native_label": "Hinglish (Hindi + English)",
        "short_label": "Hinglish",
        "speech_locale": "en-IN",
        "prompt_instruction": (
            "Respond strictly in natural conversational Hinglish — Hindi written in Latin/Roman "
            "script mixed smoothly with English technical terms (like REST API, ForeignKey, SQL, "
            "JWT, ORM, indexing, trade-offs, latency). Sound warm and realistic like an Indian "
            "senior software engineer conducting a mock interview."
        ),
    },
}

LANGUAGE_CHOICES = [
    (code, meta["native_label"]) for code, meta in LANGUAGE_CONFIG.items()
]


def normalize_language(language: str | None) -> str:
    code = (language or DEFAULT_LANGUAGE).strip().lower()
    return code if code in LANGUAGE_CONFIG else DEFAULT_LANGUAGE


def get_language_meta(language: str | None) -> dict[str, str]:
    return LANGUAGE_CONFIG[normalize_language(language)]


def get_language_label(language: str | None) -> str:
    return get_language_meta(language)["label"]


def get_speech_locale(language: str | None) -> str:
    return get_language_meta(language)["speech_locale"]


def get_prompt_instruction(language: str | None) -> str:
    return get_language_meta(language)["prompt_instruction"]
