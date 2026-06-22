import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'summarizer_project.settings')
app = Celery('summarizer_project')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()