"""DRF JSON API views for PrepGo interactive flows."""

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import InterviewSession, QuestionAnswer, Resume
from .serializers import (
    InterviewSessionSerializer,
    QuestionAnswerSerializer,
    ResumeSerializer,
    StartSessionInputSerializer,
    SubmitAnswerInputSerializer,
)
from .services.ai_interviewer import (
    build_report_summary,
    evaluate_and_generate_next,
    generate_first_question,
)
from .services.elevenlabs_tts import synthesize_speech
from .services.resume_parser import (
    ResumeValidationError,
    extract_text_from_pdf,
    validate_pdf_upload,
)


class HealthCheckAPIView(APIView):
    """Lightweight health check for Render/Railway and smoke testing."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(
            {
                "status": "ok",
                "app": "PrepGo",
                "llm_provider": settings.LLM_PROVIDER,
                "tts_provider": "elevenlabs" if settings.ELEVENLABS_API_KEY else "browser",
            }
        )


class ResumeListAPIView(APIView):
    """List current user's uploaded resumes."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        resumes = Resume.objects.filter(user=request.user)
        return Response({"resumes": ResumeSerializer(resumes, many=True).data})


class ResumeUploadAPIView(APIView):
    """POST /api/resumes/upload/ — Strict PDF validation + pypdf text extraction."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded_file = request.FILES.get("file")
        title = (request.data.get("title") or "").strip()

        try:
            validate_pdf_upload(uploaded_file)
            extracted_text = extract_text_from_pdf(uploaded_file)
        except ResumeValidationError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if not title:
            base_name = uploaded_file.name.rsplit(".", 1)[0]
            title = base_name.replace("_", " ").replace("-", " ").strip()[:150] or "My Resume"

        resume = Resume.objects.create(
            user=request.user,
            title=title[:150],
            file=uploaded_file,
            extracted_text=extracted_text,
        )

        return Response(
            {
                "message": "Resume uploaded and parsed successfully.",
                "resume": ResumeSerializer(resume).data,
                "warning": (
                    ""
                    if extracted_text
                    else "This PDF appears to be image-only or scanned; PrepGo will tailor questions primarily from your target role."
                ),
            },
            status=status.HTTP_201_CREATED,
        )


class ResumeDeleteAPIView(APIView):
    """DELETE /api/resumes/<id>/ — Remove a user's uploaded resume."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, resume_id: int):
        resume = get_object_or_404(Resume, id=resume_id, user=request.user)
        if resume.file:
            resume.file.delete(save=False)
        resume.delete()
        return Response({"message": "Resume deleted."}, status=status.HTTP_200_OK)


class StartSessionAPIView(APIView):
    """POST /api/sessions/start/ — Create InterviewSession, generate Q1 + TTS audio."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def post(self, request):
        serializer = StartSessionInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid interview configuration.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        resume = None
        resume_id = data.get("resume_id")
        if resume_id is not None:
            resume = get_object_or_404(Resume, id=resume_id, user=request.user)

        resume_text = resume.extracted_text if resume else ""
        language = data.get("language", "en")
        first_question_text = generate_first_question(
            target_role=data["target_role"],
            difficulty=data["difficulty"],
            resume_text=resume_text,
            language=language,
        )

        with transaction.atomic():
            session = InterviewSession.objects.create(
                user=request.user,
                resume=resume,
                target_role=data["target_role"].strip(),
                difficulty=data["difficulty"],
                language=language,
                total_questions=data["total_questions"],
                status=InterviewSession.Status.IN_PROGRESS,
            )
            first_qa = QuestionAnswer.objects.create(
                session=session,
                order=1,
                question_text=first_question_text,
            )

        audio = synthesize_speech(first_question_text, language=session.language)

        return Response(
            {
                "language": session.language,
                "language_label": session.language_label,
                "speech_locale": session.speech_locale,
                "session": InterviewSessionSerializer(session).data,
                "current_question": QuestionAnswerSerializer(first_qa).data,
                "audio": audio,
                "redirect_url": reverse("interview_room", args=[session.id]),
            },
            status=status.HTTP_201_CREATED,
        )


class CurrentQuestionAPIView(APIView):
    """GET /api/sessions/<id>/current/ — Fetch active question + TTS audio for live room."""

    permission_classes = [IsAuthenticated]

    def get(self, request, session_id: int):
        session = get_object_or_404(InterviewSession, id=session_id, user=request.user)

        if session.status == InterviewSession.Status.COMPLETED:
            return Response(
                {
                    "status": "completed",
                    "language": session.language,
                    "language_label": session.language_label,
                    "speech_locale": session.speech_locale,
                    "session": InterviewSessionSerializer(session).data,
                    "report_url": reverse("interview_report", args=[session.id]),
                }
            )

        current_qa = session.qa_items.filter(user_answer="").order_by("order").first()
        if current_qa is None:
            session.mark_completed()
            return Response(
                {
                    "status": "completed",
                    "language": session.language,
                    "language_label": session.language_label,
                    "speech_locale": session.speech_locale,
                    "session": InterviewSessionSerializer(session).data,
                    "report_url": reverse("interview_report", args=[session.id]),
                }
            )

        audio = synthesize_speech(current_qa.question_text, language=session.language)
        return Response(
            {
                "status": "in_progress",
                "language": session.language,
                "language_label": session.language_label,
                "speech_locale": session.speech_locale,
                "session": InterviewSessionSerializer(session).data,
                "current_question": QuestionAnswerSerializer(current_qa).data,
                "audio": audio,
                "progress": {
                    "current": current_qa.order,
                    "total": session.total_questions,
                    "percent": round(((current_qa.order - 1) / session.total_questions) * 100),
                },
            }
        )


class SubmitAnswerAPIView(APIView):
    """POST /api/sessions/<id>/answer/ — Evaluate answer, return next question + audio or complete."""

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def post(self, request, session_id: int):
        session = get_object_or_404(InterviewSession, id=session_id, user=request.user)

        if session.status == InterviewSession.Status.COMPLETED:
            return Response(
                {
                    "error": "This interview session is already completed.",
                    "status": "completed",
                    "report_url": reverse("interview_report", args=[session.id]),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = SubmitAnswerInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Please provide a non-empty answer.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_answer = serializer.validated_data["resolved_answer"]
        current_qa = session.qa_items.filter(user_answer="").order_by("order").first()
        if current_qa is None:
            session.mark_completed()
            return Response(
                {
                    "status": "completed",
                    "overall_score": session.overall_score,
                    "report_url": reverse("interview_report", args=[session.id]),
                }
            )

        history = [
            {"order": qa.order, "question": qa.question_text, "answer": qa.user_answer}
            for qa in session.qa_items.exclude(user_answer="").order_by("order")
        ]
        resume_text = session.resume.extracted_text if session.resume else ""
        next_order = current_qa.order + 1

        result = evaluate_and_generate_next(
            target_role=session.target_role,
            difficulty=session.difficulty,
            resume_text=resume_text,
            history=history,
            current_question=current_qa.question_text,
            user_answer=user_answer,
            next_order=next_order,
            total_questions=session.total_questions,
            language=session.language,
        )

        with transaction.atomic():
            current_qa.user_answer = user_answer
            current_qa.score = result["score"]
            current_qa.feedback = result["feedback"]
            current_qa.improved_answer = result["improved_answer"]
            current_qa.save(
                update_fields=["user_answer", "score", "feedback", "improved_answer"]
            )

            next_qa = None
            if next_order <= session.total_questions and result.get("next_question"):
                next_qa = QuestionAnswer.objects.create(
                    session=session,
                    order=next_order,
                    question_text=result["next_question"],
                )
                session.recalculate_overall_score()
            else:
                session.mark_completed()

        evaluation_payload = {
            "question_order": current_qa.order,
            "score": current_qa.score,
            "feedback": current_qa.feedback,
            "improved_answer": current_qa.improved_answer,
            "provider": result.get("provider", "mock"),
        }

        if session.status == InterviewSession.Status.COMPLETED or next_qa is None:
            return Response(
                {
                    "status": "completed",
                    "language": session.language,
                    "language_label": session.language_label,
                    "speech_locale": session.speech_locale,
                    "session": InterviewSessionSerializer(session).data,
                    "evaluation": evaluation_payload,
                    "overall_score": session.overall_score,
                    "report_url": reverse("interview_report", args=[session.id]),
                    "progress": {
                        "current": session.total_questions,
                        "total": session.total_questions,
                        "percent": 100,
                    },
                }
            )

        audio = synthesize_speech(next_qa.question_text, language=session.language)
        return Response(
            {
                "status": "in_progress",
                "language": session.language,
                "language_label": session.language_label,
                "speech_locale": session.speech_locale,
                "session": InterviewSessionSerializer(session).data,
                "evaluation": evaluation_payload,
                "current_question": QuestionAnswerSerializer(next_qa).data,
                "audio": audio,
                "progress": {
                    "current": next_qa.order,
                    "total": session.total_questions,
                    "percent": round((current_qa.order / session.total_questions) * 100),
                },
            }
        )


class SessionReportAPIView(APIView):
    """GET /api/sessions/<id>/report/ — Structured feedback report JSON."""

    permission_classes = [IsAuthenticated]

    def get(self, request, session_id: int):
        session = get_object_or_404(
            InterviewSession.objects.select_related("resume"),
            id=session_id,
            user=request.user,
        )
        qa_items = list(session.qa_items.all().order_by("order"))
        if session.overall_score is None and any(qa.score is not None for qa in qa_items):
            session.recalculate_overall_score()

        summary = build_report_summary(session, qa_items)

        return Response(
            {
                "language": session.language,
                "language_label": session.language_label,
                "speech_locale": session.speech_locale,
                "session": InterviewSessionSerializer(session).data,
                "summary": summary,
                "questions": QuestionAnswerSerializer(qa_items, many=True).data,
            }
        )
