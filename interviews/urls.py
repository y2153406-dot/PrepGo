"""Django template page URL routes."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("interview/<int:session_id>/", views.interview_room_view, name="interview_room"),
    path("report/<int:session_id>/", views.interview_report_view, name="interview_report"),
]
