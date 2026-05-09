"""
Celery tasks for the distributed task queue.

Three production-style tasks, each with:
  - autoretry_for=(Exception,)  — auto-retry on any failure
  - retry_backoff=True          — exponential backoff between retries
  - retry_jitter=True           — random jitter to avoid thundering herd
  - max_retries=5               — cap at 5 attempts

Queue routing (set in settings.CELERY_TASK_ROUTES):
  resize_image  → high    (CPU-bound, latency-sensitive)
  send_email    → default
  generate_pdf  → low     (background, can wait)
"""
import base64
import io
import logging

from celery import shared_task

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 1. Image Resize  (queue: high)
# ---------------------------------------------------------------------------

@shared_task(
    bind=True,
    name="tasks.tasks.resize_image",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def resize_image(self, image_b64: str, width: int, height: int) -> dict:
    """
    Decode a base64-encoded image, resize it to (width x height) using
    Pillow with LANCZOS resampling, and return the result as base64.

    Args:
        image_b64: Base64-encoded source image (any PIL-supported format).
        width:     Target width in pixels.
        height:    Target height in pixels.

    Returns:
        dict with keys: status, original_size, new_size, format, image_b64
    """
    from PIL import Image  # imported here so the worker boots without Pillow errors

    logger.info(
        "resize_image | attempt=%d | target=%dx%d",
        self.request.retries + 1,
        width,
        height,
    )

    raw = base64.b64decode(image_b64)
    img = Image.open(io.BytesIO(raw))
    original_size = list(img.size)
    fmt = img.format or "PNG"

    resized = img.resize((width, height), Image.LANCZOS)

    buf = io.BytesIO()
    resized.save(buf, format=fmt)
    buf.seek(0)
    result_b64 = base64.b64encode(buf.read()).decode("utf-8")

    logger.info("resize_image | done | %s → %dx%d", original_size, width, height)
    return {
        "status": "success",
        "original_size": original_size,
        "new_size": [width, height],
        "format": fmt,
        "image_b64": result_b64,
    }


# ---------------------------------------------------------------------------
# 2. Send Email — DEMO MODE  (queue: default)
# ---------------------------------------------------------------------------

@shared_task(
    bind=True,
    name="tasks.tasks.send_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def send_email(self, to: str, subject: str, body: str) -> dict:
    """
    Demo-mode email task.

    In a real deployment, swap the logger.info block for smtplib / SendGrid /
    SES. For now, the task logs the email content and simulates a short delay.

    Args:
        to:      Recipient email address.
        subject: Email subject line.
        body:    Plain-text email body.

    Returns:
        dict with keys: status, to, subject
    """
    import time

    logger.info(
        "send_email | attempt=%d | to=%s",
        self.request.retries + 1,
        to,
    )

    # Simulate network latency
    time.sleep(0.5)

    logger.info(
        "\n"
        "╔══════════════════════════════╗\n"
        "║       [DEMO EMAIL SENT]      ║\n"
        "╠══════════════════════════════╣\n"
        "║  To:      %-20s║\n"
        "║  Subject: %-20s║\n"
        "║  Body:    %-20s║\n"
        "╚══════════════════════════════╝",
        to[:20],
        subject[:20],
        body[:20],
    )

    return {
        "status": "sent (demo mode)",
        "to": to,
        "subject": subject,
        "note": "Configure SMTP env vars for real sending.",
    }


# ---------------------------------------------------------------------------
# 3. Generate PDF  (queue: low)
# ---------------------------------------------------------------------------

@shared_task(
    bind=True,
    name="tasks.tasks.generate_pdf",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def generate_pdf(self, title: str, content: str) -> dict:
    """
    Generate a PDF from a title + multi-paragraph text string using
    ReportLab, and return it as a base64-encoded string.

    Args:
        title:   Document title (rendered as a heading).
        content: Body text — newlines become paragraph breaks.

    Returns:
        dict with keys: status, title, pdf_b64, page_count
    """
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    logger.info(
        "generate_pdf | attempt=%d | title=%s",
        self.request.retries + 1,
        title,
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=inch,
        bottomMargin=inch,
    )
    styles = getSampleStyleSheet()
    story = []

    # Title
    story.append(Paragraph(title, styles["Title"]))
    story.append(Spacer(1, 0.25 * inch))

    # Body paragraphs
    for para in content.split("\n"):
        if para.strip():
            story.append(Paragraph(para.strip(), styles["BodyText"]))
            story.append(Spacer(1, 0.1 * inch))

    doc.build(story)
    buf.seek(0)
    pdf_b64 = base64.b64encode(buf.read()).decode("utf-8")

    logger.info("generate_pdf | done | title=%s", title)
    return {
        "status": "success",
        "title": title,
        "pdf_b64": pdf_b64,
        "note": "Base64-decode the pdf_b64 field to get the raw PDF bytes.",
    }
