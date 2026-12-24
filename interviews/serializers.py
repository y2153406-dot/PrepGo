"""DRF serializers for PrepGo APIs."""

from rest_framework import serializers

from .constants import CUSTOM_ROLE_VALUE, TARGET_ROLE_MAX_LENGTH
from .languages import DEFAULT_LANGUAGE, LANGUAGE_CHOICES
from .models import InterviewSession, QuestionAnswer, Resume


class ResumeSerializer(serializers.ModelSerializer):
    filename = serializers.SerializerMethodField()
    text_preview = serializers.SerializerMethodField()
    char_count = serializers.SerializerMethodField()

    class Meta:
        model = Resume
        fields = [
            "id",
            "title",
            "filename",
            "char_count",
            "text_preview",
            "created_at",
        ]

    def get_filename(self, obj: Resume) -> str:
        return obj.file.name.split("/")[-1] if obj.file else ""

    def get_text_preview(self, obj: Resume) -> str:
        preview = (obj.extracted_text or "").strip().replace("\n", " ")
        return preview[:180] + ("…" if len(preview) > 180 else "")

    def get_char_count(self, obj: Resume) -> int:
        return len(obj.extracted_text or "")


class QuestionAnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuestionAnswer
        fields = [
            "id",
            "order",
            "question_text",
            "user_answer",
            "score",
            "feedback",
            "improved_answer",
            "created_at",
        ]


class InterviewSessionSerializer(serializers.ModelSerializer):
    resume_title = serializers.SerializerMethodField()
    answered_count = serializers.IntegerField(read_only=True)
    score_band = serializers.CharField(read_only=True)
    language_label = serializers.CharField(read_only=True)
    speech_locale = serializers.CharField(read_only=True)

    class Meta:
        model = InterviewSession
        fields = [
            "id",
            "target_role",
            "difficulty",
            "language",
            "language_label",
            "speech_locale",
            "status",
            "total_questions",
            "answered_count",
            "overall_score",
            "score_band",
            "resume",
            "resume_title",
            "created_at",
            "completed_at",
        ]

    def get_resume_title(self, obj: InterviewSession) -> str | None:
        return obj.resume.title if obj.resume else None


class StartSessionInputSerializer(serializers.Serializer):
    resume_id = serializers.IntegerField(required=False, allow_null=True)
    target_role = serializers.CharField(
        max_length=TARGET_ROLE_MAX_LENGTH,
        trim_whitespace=True,
    )
    difficulty = serializers.ChoiceField(
        choices=InterviewSession.Difficulty.choices,
        default=InterviewSession.Difficulty.MEDIUM,
    )
    language = serializers.ChoiceField(
        choices=LANGUAGE_CHOICES,
        default=DEFAULT_LANGUAGE,
        required=False,
    )
    total_questions = serializers.IntegerField(min_value=1, max_value=12, default=5)

    def validate_target_role(self, value: str) -> str:
        cleaned = " ".join((value or "").split()).strip()
        if not cleaned or cleaned == CUSTOM_ROLE_VALUE:
            raise serializers.ValidationError("Please choose a target role or enter a custom role name.")
        if len(cleaned) < 2:
            raise serializers.ValidationError("Target role name must be at least 2 characters long.")
        if len(cleaned) > TARGET_ROLE_MAX_LENGTH:
            raise serializers.ValidationError(
                f"Target role name must be {TARGET_ROLE_MAX_LENGTH} characters or fewer."
            )
        return cleaned


class SubmitAnswerInputSerializer(serializers.Serializer):
    answer = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)
    user_answer = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)

    def validate(self, attrs):
        text = attrs.get("answer")
        if text is None:
            text = attrs.get("user_answer", "")
        text = (text or "").strip()
        if not text:
            raise serializers.ValidationError(
                {"answer": "Please speak or type your answer before submitting."}
            )
        attrs["resolved_answer"] = text[:6000]
        return attrs
