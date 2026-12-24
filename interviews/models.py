"""Database models for PrepGo mock interviews."""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from .languages import (
    DEFAULT_LANGUAGE,
    LANGUAGE_CHOICES,
    get_language_label,
    get_language_meta,
    get_speech_locale,
)


def resume_upload_path(instance, filename: str) -> str:
    safe_name = filename.replace(" ", "_")
    return f"resumes/user_{instance.user_id}/{safe_name}"


class Resume(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resumes",
    )
    title = models.CharField(max_length=150)
    file = models.FileField(upload_to=resume_upload_path)
    extracted_text = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.user.username})"


class InterviewSession(models.Model):
    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy (Foundations)"
        MEDIUM = "medium", "Medium (Campus Placement)"
        HARD = "hard", "Hard (Deep Dive)"

    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="interview_sessions",
    )
    resume = models.ForeignKey(
        Resume,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions",
    )
    target_role = models.CharField(max_length=150)
    difficulty = models.CharField(
        max_length=16,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
    )
    language = models.CharField(
        max_length=16,
        choices=LANGUAGE_CHOICES,
        default=DEFAULT_LANGUAGE,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )
    total_questions = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    overall_score = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.target_role} — {self.user.username} ({self.status})"

    @property
    def answered_count(self) -> int:
        return self.qa_items.exclude(user_answer="").count()

    def recalculate_overall_score(self) -> float:
        scores = list(
            self.qa_items.filter(score__isnull=False).values_list("score", flat=True)
        )
        avg = round(sum(scores) / len(scores), 1) if scores else 0.0
        self.overall_score = avg
        self.save(update_fields=["overall_score"])
        return avg

    def mark_completed(self) -> None:
        self.recalculate_overall_score()
        self.status = self.Status.COMPLETED
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at", "overall_score"])

    @property
    def language_label(self) -> str:
        return get_language_label(self.language)

    @property
    def language_native_label(self) -> str:
        return get_language_meta(self.language)["native_label"]

    @property
    def speech_locale(self) -> str:
        return get_speech_locale(self.language)

    @property
    def score_band(self) -> str:
        if self.overall_score is None:
            return "Pending"
        if self.overall_score >= 8.0:
            return "Interview Ready"
        if self.overall_score >= 6.0:
            return "Solid Foundation"
        if self.overall_score >= 4.0:
            return "Needs Practice"
        return "Early Prep"


class QuestionAnswer(models.Model):
    session = models.ForeignKey(
        InterviewSession,
        on_delete=models.CASCADE,
        related_name="qa_items",
    )
    order = models.PositiveSmallIntegerField()
    question_text = models.TextField()
    user_answer = models.TextField(blank=True, default="")
    score = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(10.0)],
    )
    feedback = models.TextField(blank=True, default="")
    improved_answer = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order"]
        unique_together = ("session", "order")

    def __str__(self) -> str:
        return f"Session #{self.session_id} — Q{self.order}"
