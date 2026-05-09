"""
DRF API views for the distributed task queue.

Endpoints:
  POST /api/tasks/resize-image/   → submit image resize task (high queue)
  POST /api/tasks/send-email/     → submit email task       (default queue)
  POST /api/tasks/generate-pdf/   → submit PDF task         (low queue)
  GET  /api/results/<task_id>/    → fetch result by task ID
  GET  /api/tasks/active/         → list active tasks across all workers
  GET  /api/tasks/pending/        → list pending (queued) tasks
  POST /api/tasks/revoke/<id>/    → soft-cancel a pending task
  POST /api/tasks/abort/<id>/     → hard-kill a running task
"""
import ast
import logging
import os

from drf_spectacular.utils import OpenApiResponse, extend_schema

import pika
from celery.result import AsyncResult
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    ActiveTaskSerializer,
    GeneratePdfSerializer,
    PendingTaskSerializer,
    ResizeImageSerializer,
    SendEmailSerializer,
    TaskResultSerializer,
    TaskSubmittedSerializer,
)
from .tasks import generate_pdf, resize_image, send_email

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _get_celery_app():
    from django.conf import settings as s
    return s.CELERY_BROKER_URL  # noqa — just to access settings lazily


def _celery_app():
    """Return the Celery app bound to this Django project."""
    from taskqueue.celery import app
    return app


def _workers_exist() -> bool:
    inspector = _celery_app().control.inspect()
    return bool(inspector.ping())


def _poll_queue(queue_name: str) -> list:
    """Drain messages from a RabbitMQ queue without acknowledging them."""
    rabbitmq_host = os.environ.get("RABBITMQ_HOST", "localhost")
    rabbitmq_port = int(os.environ.get("RABBITMQ_PORT", "5672"))
    params = pika.ConnectionParameters(host=rabbitmq_host, port=rabbitmq_port)
    conn = pika.BlockingConnection(params)
    channel = conn.channel()
    channel.queue_declare(queue_name, durable=True)

    messages = []
    while True:
        method_frame, properties, _ = channel.basic_get(
            queue=queue_name, auto_ack=False
        )
        if method_frame is None:
            break
        meta = properties.headers or {}
        messages.append(
            {
                "task_id": meta.get("id", ""),
                "task": meta.get("task", ""),
                "retries": meta.get("retries", 0),
                "args": ast.literal_eval(meta.get("argsrepr", "[]")),
                "kwargs": ast.literal_eval(meta.get("kwargsrepr", "{}")),
            }
        )
    conn.close()
    return messages


# ---------------------------------------------------------------------------
# Task submission views
# ---------------------------------------------------------------------------

class ResizeImageView(APIView):
    """Submit an image resize task to the **high** priority queue."""

    @extend_schema(
        request=ResizeImageSerializer,
        responses={202: TaskSubmittedSerializer},
        summary="Submit image resize task",
        description="Enqueues an image resize job on the **high** priority queue. Returns a task_id to poll for results.",
    )
    def post(self, request):
        ser = ResizeImageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        result = resize_image.apply_async(
            kwargs={
                "image_b64": data["image_b64"],
                "width": data["width"],
                "height": data["height"],
            },
            priority=data["priority"],
        )
        return Response(
            {"task_id": result.task_id, "status": result.status, "queue": "high"},
            status=status.HTTP_202_ACCEPTED,
        )


class SendEmailView(APIView):
    """Submit an email task to the **default** queue (demo mode — logs only)."""

    @extend_schema(
        request=SendEmailSerializer,
        responses={202: TaskSubmittedSerializer},
        summary="Submit email task",
        description="Enqueues an email task on the **default** queue. In demo mode the email is logged to stdout instead of being sent.",
    )
    def post(self, request):
        ser = SendEmailSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        result = send_email.apply_async(
            kwargs={"to": data["to"], "subject": data["subject"], "body": data["body"]},
            priority=data["priority"],
        )
        return Response(
            {"task_id": result.task_id, "status": result.status, "queue": "default"},
            status=status.HTTP_202_ACCEPTED,
        )


class GeneratePdfView(APIView):
    """Submit a PDF generation task to the **low** priority queue."""

    @extend_schema(
        request=GeneratePdfSerializer,
        responses={202: TaskSubmittedSerializer},
        summary="Submit PDF generation task",
        description="Enqueues a PDF generation job on the **low** priority queue using ReportLab. Returns base64-encoded PDF in the result.",
    )
    def post(self, request):
        ser = GeneratePdfSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        result = generate_pdf.apply_async(
            kwargs={"title": data["title"], "content": data["content"]},
            priority=data["priority"],
        )
        return Response(
            {"task_id": result.task_id, "status": result.status, "queue": "low"},
            status=status.HTTP_202_ACCEPTED,
        )


# ---------------------------------------------------------------------------
# Result & introspection views
# ---------------------------------------------------------------------------

class TaskResultView(APIView):
    """Fetch the current status and result of any task by its ID."""

    @extend_schema(
        responses={200: TaskResultSerializer},
        summary="Get task result",
        description="Poll this endpoint with the task_id returned from any POST /tasks/* endpoint. Status will be PENDING → STARTED → SUCCESS / FAILURE.",
    )
    def get(self, request, task_id: str):
        res = AsyncResult(task_id)
        result_value = res.result
        if isinstance(result_value, Exception):
            result_value = str(result_value)
        return Response(
            {
                "task_id": res.task_id,
                "status": res.status,
                "successful": res.successful(),
                "result": result_value,
                "date_done": res.date_done,
            }
        )


class ActiveTasksView(APIView):
    """List all tasks currently being executed across all workers."""

    @extend_schema(
        responses={200: ActiveTaskSerializer(many=True)},
        summary="List active tasks",
        description="Returns all tasks currently being processed by Celery workers.",
    )
    def get(self, request):
        inspector = _celery_app().control.inspect()
        active = inspector.active() or {}
        result = []
        for worker, task_list in active.items():
            for t in task_list:
                delivery = t.pop("delivery_info", {})
                result.append(
                    {
                        "task_id": t.get("id"),
                        "task": t.get("name"),
                        "worker": worker,
                        "priority": delivery.get("priority", 0),
                    }
                )
        return Response(result)


class PendingTasksView(APIView):
    """List tasks currently waiting in all three priority queues."""

    @extend_schema(
        responses={200: PendingTaskSerializer(many=True)},
        summary="List pending tasks",
        description="Returns all tasks waiting in the high, default, and low RabbitMQ queues.",
    )
    def get(self, request):
        messages = []
        for q in ("high", "default", "low"):
            try:
                messages.extend(_poll_queue(q))
            except Exception as exc:  # noqa
                logger.warning("Could not poll queue '%s': %s", q, exc)
        return Response(messages)


class RevokeTaskView(APIView):
    """Soft-cancel a task: it will be discarded when the worker picks it up."""

    @extend_schema(
        request=None,
        responses={200: OpenApiResponse(description="Task revoked successfully.")},
        summary="Revoke (soft-cancel) a task",
        description="Tells the worker to discard this task when it is next picked up. Does not affect already-running tasks.",
    )
    def post(self, request, task_id: str):
        if not _workers_exist():
            return Response(
                {"message": f"Revoke failed — no workers online."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        _celery_app().control.revoke(task_id)
        return Response({"message": f"Task {task_id} revoked."})


class AbortTaskView(APIView):
    """Hard-kill a running task (sends SIGTERM to the worker process)."""

    @extend_schema(
        request=None,
        responses={200: OpenApiResponse(description="Task aborted successfully.")},
        summary="Abort (hard-kill) a running task",
        description="Sends SIGTERM to the worker process executing this task. Use with caution.",
    )
    def post(self, request, task_id: str):
        if not _workers_exist():
            return Response(
                {"message": f"Abort failed — no workers online."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        _celery_app().control.revoke(task_id, terminate=True)
        return Response({"message": f"Task {task_id} aborted."})
