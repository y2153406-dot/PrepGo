"""DRF API URL routes."""

from django.urls import path

from . import api_views

urlpatterns = [
    path("health/", api_views.HealthCheckAPIView.as_view(), name="api_health"),
    path("resumes/", api_views.ResumeListAPIView.as_view(), name="api_resume_list"),
    path("resumes/upload/", api_views.ResumeUploadAPIView.as_view(), name="api_resume_upload"),
    path("resumes/<int:resume_id>/", api_views.ResumeDeleteAPIView.as_view(), name="api_resume_delete"),
    path("sessions/start/", api_views.StartSessionAPIView.as_view(), name="api_session_start"),
    path("sessions/<int:session_id>/current/", api_views.CurrentQuestionAPIView.as_view(), name="api_session_current"),
    path("sessions/<int:session_id>/answer/", api_views.SubmitAnswerAPIView.as_view(), name="api_session_answer"),
    path("sessions/<int:session_id>/report/", api_views.SessionReportAPIView.as_view(), name="api_session_report"),
]
