"""Django admin registrations for PrepGo."""

from django.contrib import admin

from .models import InterviewSession, QuestionAnswer, Resume


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "created_at")
    search_fields = ("title", "user__username", "user__email")
    readonly_fields = ("created_at",)


class QuestionAnswerInline(admin.TabularInline):
    model = QuestionAnswer
    extra = 0
    readonly_fields = ("order", "score", "created_at")


@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "target_role",
        "user",
        "language",
        "difficulty",
        "status",
        "total_questions",
        "overall_score",
        "created_at",
    )
    list_filter = ("status", "difficulty", "language")
    search_fields = ("target_role", "user__username", "user__email")
    inlines = [QuestionAnswerInline]


@admin.register(QuestionAnswer)
class QuestionAnswerAdmin(admin.ModelAdmin):
    list_display = ("id", "session", "order", "score", "created_at")
    list_filter = ("session__difficulty",)
    search_fields = ("question_text", "user_answer")
