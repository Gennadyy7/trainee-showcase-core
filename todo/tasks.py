import asyncio
from datetime import timedelta

import aioboto3
from botocore.exceptions import BotoCoreError, ClientError
from celery import shared_task
from django.conf import settings
from django.db.models import Avg, F
from django.utils import timezone

from core.kafka_utils import KafkaManager

from .models import Invitation, Notification, Project, Task, TaskExecutionLog, User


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


@shared_task
def send_analytics_data():
    """
    Collects and sends analytics data to Kafka:
    - Project statistics: task counts, status distribution, user counts and average task duration
    - User statistics: project participation and weekly completed tasks
    - Sends compiled data to the ANALYTICS Kafka topic
    """
    now = timezone.now()
    last_week = now - timedelta(days=7)

    analytics_data = {
        "projects": [],
        "users": [],
    }

    for project in Project.objects.prefetch_related("tasks", "users").all():
        task_queryset = project.tasks.all()
        task_count = task_queryset.count()

        status_distribution = {}
        for status_code, status_label in Task.STATUS_CHOICES.items():
            count = task_queryset.filter(status=status_code).count()
            if count > 0:
                status_distribution[status_label] = count

        user_count = project.users.count()

        avg_duration = (
            TaskExecutionLog.objects.filter(
                task__project=project, end_time__isnull=False, cancelled=False
            )
            .annotate(duration=F("end_time") - F("start_time"))
            .aggregate(avg_duration=Avg("duration"))["avg_duration"]
        )

        analytics_data["projects"].append(
            {
                "project_id": str(project.id),
                "task_count": task_count,
                "status_distribution": status_distribution,
                "user_count": user_count,
                "avg_task_time": str(avg_duration) if avg_duration else None,
            }
        )

    for user in User.objects.prefetch_related("projects", "assigned_tasks").all():
        project_count = user.projects.count()

        completed_tasks_weekly = TaskExecutionLog.objects.filter(
            performers=user, end_time__isnull=False, cancelled=False, end_time__gte=last_week
        ).count()

        analytics_data["users"].append(
            {
                "user_id": str(user.id),
                "project_count": project_count,
                "weekly_completed_tasks": completed_tasks_weekly,
            }
        )

    kafka_manager = KafkaManager()
    message = {
        "event_type": "ANALYTICS_DATA",
        "data": analytics_data,
        "timestamp": now.isoformat(),
    }
    print("Будет отправлено такое сообщение для аналитики:", message)
    kafka_manager.send_message(settings.KAFKA_CORE_TO_ANALYTICS_TOPIC, message)

    return "Done"
