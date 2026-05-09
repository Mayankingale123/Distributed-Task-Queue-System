"""
Celery application factory for the Django project.

Pattern:
  - Read Django settings via config_from_object (namespace='CELERY')
  - autodiscover_tasks() picks up tasks.py in every INSTALLED_APP
"""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "taskqueue.settings")

app = Celery("taskqueue")

# Namespace 'CELERY' means all celery-related settings must start with CELERY_
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks from all INSTALLED_APPS
app.autodiscover_tasks()
