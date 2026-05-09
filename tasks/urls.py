"""URL patterns for the tasks app."""
from django.urls import path

from . import views

app_name = "tasks"

urlpatterns = [
    # ── Task submission ───────────────────────────────────────────────────
    path(
        "tasks/resize-image/",
        views.ResizeImageView.as_view(),
        name="resize-image",
    ),
    path(
        "tasks/send-email/",
        views.SendEmailView.as_view(),
        name="send-email",
    ),
    path(
        "tasks/generate-pdf/",
        views.GeneratePdfView.as_view(),
        name="generate-pdf",
    ),

    # ── Result & introspection ────────────────────────────────────────────
    path(
        "results/<str:task_id>/",
        views.TaskResultView.as_view(),
        name="task-result",
    ),
    path(
        "tasks/active/",
        views.ActiveTasksView.as_view(),
        name="active-tasks",
    ),
    path(
        "tasks/pending/",
        views.PendingTasksView.as_view(),
        name="pending-tasks",
    ),

    # ── Control ───────────────────────────────────────────────────────────
    path(
        "tasks/revoke/<str:task_id>/",
        views.RevokeTaskView.as_view(),
        name="revoke-task",
    ),
    path(
        "tasks/abort/<str:task_id>/",
        views.AbortTaskView.as_view(),
        name="abort-task",
    ),
]
