from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from .models import Task


@shared_task
def notify_task_deadline():
    """..."""
    now = timezone.localtime()
    notification_window_start = now + timedelta(hours=1) - timedelta(minutes=1)
    notification_window_end = now + timedelta(hours=1) + timedelta(minutes=1)

    tasks_to_notify = Task.objects.filter(
        deadline__gte=notification_window_start, deadline__lt=notification_window_end
    )
    # tasks_to_notify = Task.objects.all()
    print("tasks to notify:", tasks_to_notify)

    for task in tasks_to_notify:
        print("task performers:", task.performers.all())
        for performer in task.performers.all():
            send_mail(
                subject=f"Reminder: the deadline for the task {task.title}",
                message=(
                    f"The deadline for the task {task.title} is approaching in 1 hour. "
                    f"Check the details in your account."
                ),
                from_email="todo_email@gmail.com",
                recipient_list=[performer.email],
                fail_silently=False,
            )
    return "Done"
