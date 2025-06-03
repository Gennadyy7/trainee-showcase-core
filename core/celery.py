from __future__ import absolute_import, unicode_literals

import os

from celery import Celery
from django.conf import settings

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

app = Celery("core")
app.conf.enable_utc = False

app.conf.update(timezone="Europe/Minsk")

app.config_from_object(settings, namespace="CELERY")

# Celery Beat Settings
app.conf.beat_schedule = {
    "notify-task-deadlines": {
        "task": "todo.tasks.notify_task_deadline",
        "schedule": 30.0,
    },
    "send-analytics-data": {
        "task": "todo.tasks.send_analytics_data",
        "schedule": 60.0,
        # "schedule": crontab(minute=0, hour="*"),
    },
}

app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    """Debug celery task."""
    print(f"Request: {self.request!r}")
