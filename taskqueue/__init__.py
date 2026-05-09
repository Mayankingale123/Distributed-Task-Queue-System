"""
taskqueue package — imports Celery app so Django auto-discovers tasks
on startup via django.setup().
"""
from .celery import app as celery_app

__all__ = ("celery_app",)
