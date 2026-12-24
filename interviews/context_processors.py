"""Template context processors exposing safe non-secret PrepGo config."""

from django.conf import settings


def prepgo_config(request):
    return {
        "PREPGO_LLM_PROVIDER": settings.LLM_PROVIDER,
        "PREPGO_ELEVENLABS_ENABLED": bool(settings.ELEVENLABS_API_KEY),
        "PREPGO_MAX_UPLOAD_MB": settings.MAX_RESUME_UPLOAD_MB,
    }
