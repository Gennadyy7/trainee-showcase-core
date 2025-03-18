import asyncio
from datetime import timedelta

import aioboto3
from botocore.exceptions import BotoCoreError, ClientError
from celery import shared_task
from django.utils import timezone

from .models import Invitation, Notification, Task


async def send_email_ses(subject, message, recipient):
    """Sending email through AWS SES using aioboto3."""
    session = aioboto3.Session(
        aws_access_key_id="test",
        aws_secret_access_key="test",
        region_name="us-east-1",
    )
    async with session.client("ses", endpoint_url="http://localstack:4566") as client:
        try:
            response = await client.send_email(
                Source="todo_email@gmail.com",
                Destination={"ToAddresses": [recipient]},
                Message={
                    "Subject": {"Data": subject},
                    "Body": {"Text": {"Data": message}},
                },
            )
            return response.get("MessageId") is not None
        except (BotoCoreError, ClientError) as e:
            print(f"Error sending email via SES: {e}")
            return False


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

            success = asyncio.run(
                send_email_ses(
                    subject=f"Reminder: the deadline for the task {task.title}",
                    message=notification.message,
                    recipient=performer.email,
                )
            )
            notification.is_sent = success
            notification.save()
        task.is_notification_sent = True
        task.save()

    return "Done"


@shared_task
def send_invitation_email(invitation_id):
    """Send a project invitation to the mail with the given role."""
    invitation = Invitation.objects.get(id=invitation_id)

    success = asyncio.run(
        send_email_ses(
            subject="You are invited to join the project.",
            message=(
                f"You are invited to join the project as an {invitation.role.name}. "
                f"Here is your token: {invitation.token}"
            ),
            recipient=invitation.invited_user.email,
        )
    )
    invitation.is_sent = success
    invitation.save()

    return "Done"
