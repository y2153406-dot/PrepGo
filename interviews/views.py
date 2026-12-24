"""Django template views for PrepGo pages."""

from django.contrib.auth.decorators import login_required
from django.db.models import Avg
from django.shortcuts import get_object_or_404, redirect, render

from .constants import (
    CUSTOM_ROLE_VALUE,
    INTERVIEW_ROLES,
    POPULAR_ROLE_CHIPS,
    ROLE_CATEGORIES,
    TARGET_ROLE_MAX_LENGTH,
)
from .languages import LANGUAGE_CHOICES
from .models import InterviewSession, Resume
from .services.ai_interviewer import build_report_summary


def landing_view(request):
    return render(
        request,
        "landing.html",
        {
            "role_categories": ROLE_CATEGORIES,
            "total_roles_count": len(INTERVIEW_ROLES),
        },
    )


@login_required
def dashboard_view(request):
    resumes = Resume.objects.filter(user=request.user)
    sessions = InterviewSession.objects.filter(user=request.user).select_related("resume")
    completed_sessions = sessions.filter(status=InterviewSession.Status.COMPLETED)
    avg_score = completed_sessions.aggregate(avg=Avg("overall_score"))["avg"]

    stats = {
        "total_sessions": sessions.count(),
        "completed_sessions": completed_sessions.count(),
        "avg_score": round(avg_score, 1) if avg_score is not None else None,
        "resume_count": resumes.count(),
    }

    return render(
        request,
        "dashboard.html",
        {
            "resumes": resumes,
            "sessions": sessions,
            "stats": stats,
            "role_categories": ROLE_CATEGORIES,
            "popular_role_chips": POPULAR_ROLE_CHIPS,
            "custom_role_value": CUSTOM_ROLE_VALUE,
            "target_role_max_length": TARGET_ROLE_MAX_LENGTH,
            "total_roles_count": len(INTERVIEW_ROLES),
            "difficulty_choices": InterviewSession.Difficulty.choices,
            "language_choices": LANGUAGE_CHOICES,
        },
    )


@login_required
def interview_room_view(request, session_id: int):
    session = get_object_or_404(
        InterviewSession.objects.select_related("resume"),
        id=session_id,
        user=request.user,
    )
    if session.status == InterviewSession.Status.COMPLETED:
        return redirect("interview_report", session_id=session.id)

    current_qa = session.qa_items.filter(user_answer="").order_by("order").first()
    if current_qa is None:
        session.mark_completed()
        return redirect("interview_report", session_id=session.id)

    progress_percent = round(((current_qa.order - 1) / session.total_questions) * 100)

    return render(
        request,
        "interview_room.html",
        {
            "session": session,
            "current_qa": current_qa,
            "progress_percent": progress_percent,
        },
    )


@login_required
def interview_report_view(request, session_id: int):
    session = get_object_or_404(
        InterviewSession.objects.select_related("resume"),
        id=session_id,
        user=request.user,
    )
    qa_items = list(session.qa_items.all().order_by("order"))
    if session.overall_score is None and any(qa.score is not None for qa in qa_items):
        session.recalculate_overall_score()

    summary = build_report_summary(session, qa_items)

    return render(
        request,
        "report.html",
        {
            "session": session,
            "qa_items": qa_items,
            "summary": summary,
        },
    )
