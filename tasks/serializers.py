"""
DRF serializers for task request payloads and responses.
"""
from rest_framework import serializers


# ---------------------------------------------------------------------------
# Request serializers
# ---------------------------------------------------------------------------

class ResizeImageSerializer(serializers.Serializer):
    """Payload for POST /api/tasks/resize-image/"""
    image_b64 = serializers.CharField(
        help_text="Base64-encoded source image (PNG, JPEG, etc.)."
    )
    width = serializers.IntegerField(
        min_value=1, max_value=8000,
        help_text="Target width in pixels."
    )
    height = serializers.IntegerField(
        min_value=1, max_value=8000,
        help_text="Target height in pixels."
    )
    priority = serializers.IntegerField(
        min_value=0, max_value=9, default=5,
        help_text="RabbitMQ message priority (0=lowest, 9=highest)."
    )


class SendEmailSerializer(serializers.Serializer):
    """Payload for POST /api/tasks/send-email/"""
    to = serializers.EmailField(help_text="Recipient email address.")
    subject = serializers.CharField(
        max_length=255,
        help_text="Email subject line."
    )
    body = serializers.CharField(help_text="Plain-text email body.")
    priority = serializers.IntegerField(
        min_value=0, max_value=9, default=5,
        help_text="RabbitMQ message priority (0=lowest, 9=highest)."
    )


class GeneratePdfSerializer(serializers.Serializer):
    """Payload for POST /api/tasks/generate-pdf/"""
    title = serializers.CharField(
        max_length=255,
        help_text="PDF document title (rendered as heading)."
    )
    content = serializers.CharField(
        help_text="Body text; newlines become paragraph breaks."
    )
    priority = serializers.IntegerField(
        min_value=0, max_value=9, default=3,
        help_text="RabbitMQ message priority (0=lowest, 9=highest)."
    )


# ---------------------------------------------------------------------------
# Response serializers
# ---------------------------------------------------------------------------

class TaskSubmittedSerializer(serializers.Serializer):
    """Returned by every POST /api/tasks/* endpoint."""
    task_id = serializers.CharField()
    status = serializers.CharField()
    queue = serializers.CharField()


class TaskResultSerializer(serializers.Serializer):
    """Returned by GET /api/results/<task_id>/"""
    task_id = serializers.CharField()
    status = serializers.CharField()
    successful = serializers.BooleanField()
    result = serializers.JSONField(allow_null=True)
    date_done = serializers.DateTimeField(allow_null=True)


class ActiveTaskSerializer(serializers.Serializer):
    task_id = serializers.CharField()
    task = serializers.CharField()
    worker = serializers.CharField()
    priority = serializers.IntegerField()


class PendingTaskSerializer(serializers.Serializer):
    task_id = serializers.CharField()
    task = serializers.CharField()
    retries = serializers.IntegerField()
    args = serializers.ListField()
    kwargs = serializers.DictField()
