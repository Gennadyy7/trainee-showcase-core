from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from .models import Invitation, Notification, Task


@shared_task
def notify_task_deadline():
    """Notify performers about upcoming task deadlines."""
    now = timezone.localtime()
    notification_window_start = now + timedelta(hours=1) - timedelta(minutes=1)
    notification_window_end = now + timedelta(hours=1) + timedelta(minutes=1)

    tasks_to_notify = Task.objects.filter(
        deadline__gte=notification_window_start,
        deadline__lt=notification_window_end,
        is_notification_sent=False,
    )
    print("Tasks to notify:", tasks_to_notify)

    for task in tasks_to_notify:
        print("Task performers:", task.performers.all())
        for performer in task.performers.all():
            notification = Notification.objects.create(
                recipient=performer,
                task=task,
                message=f"The deadline for the task {task.title} is approaching in 1 hour.",
                is_sent=False,
            )

            sent = send_mail(
                subject=f"Reminder: the deadline for the task {task.title}",
                message=notification.message,
                from_email="todo_email@gmail.com",
                recipient_list=[performer.email],
                fail_silently=True,
            )
            notification.is_sent = bool(sent)
            notification.save()
        task.is_notification_sent = True
        task.save()

    return "Done"


@shared_task
def send_invitation_email(invitation_id):
    """Send a project invitation to the mail with the given role."""
    invitation = Invitation.objects.get(id=invitation_id)

    sent = send_mail(
        subject="You are invited to join the project.",
        message=(
            f"You are invited to join the project as an {invitation.role.name}. "
            f"Here is your token: {invitation.token}"
        ),
        from_email="todo_email@gmail.com",
        recipient_list=[invitation.invited_user],
        fail_silently=True,
    )
    invitation.is_sent = bool(sent)
    invitation.save()

    return "Done"
