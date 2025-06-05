from django.apps import apps
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.signals import post_migrate, post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from todo.models import Permission, Task, TaskExecutionLog


@receiver(post_migrate)
def generate_permissions(sender, **kwargs):  # pylint: disable=W0613
    """
    Signal handler to generate permissions for all models in the 'todo' app after migrations.

    Creates permissions for actions and editable fields of each model, ensuring that
    permissions are up-to-date with the current schema. Existing permissions are not duplicated.
    """
    print("Generating permissions...")
    for model in apps.get_models():
        if model._meta.app_label == "todo":
            model_name = model._meta.model_name
            permissions = []

            for action in Permission.ACTION_CHOICES:
                if action not in Permission.FIELD_ACTIONS:
                    permissions.append(Permission(action=action, target_model=model_name))

            for field in model._meta.get_fields():
                if field.editable and not field.auto_created:
                    if field.name != "id":
                        permissions.append(
                            Permission(
                                action=Permission.EDIT_FIELD,
                                target_model=model_name,
                                field_name=field.name,
                            )
                        )
                    if getattr(field, "null", False):
                        permissions.append(
                            Permission(
                                action=Permission.NULLIFY_FIELD,
                                target_model=model_name,
                                field_name=field.name,
                            )
                        )

            Permission.objects.bulk_create(permissions, ignore_conflicts=True)


@receiver(pre_save, sender=Task)
def reset_notification_flag_on_deadline_change(
    sender, instance, **kwargs
):  # pylint: disable=W0613
    """
    Reset the 'is_notification_sent' flag if the task's deadline is changed.
    """
    try:
        old_instance = Task.objects.get(pk=instance.pk)
        if old_instance.deadline != instance.deadline:
            instance.is_notification_sent = False
    except ObjectDoesNotExist:
        pass


@receiver(pre_save, sender=Task)
def store_previous_status(sender, instance, **kwargs):  # pylint: disable=W0613
    """Store the previous status of a Task instance before saving."""
    if instance.pk:
        try:
            old_instance = Task.objects.get(pk=instance.pk)
            instance._previous_status = old_instance.status
        except Task.DoesNotExist:
            instance._previous_status = None
    else:
        instance._previous_status = None


@receiver(post_save, sender=Task)
def handle_task_status_change(sender, instance, created, **kwargs):  # pylint: disable=W0613
    """Handle Task status changes and manage TaskExecutionLog accordingly:
    - Creates a new log when entering IN_PROGRESS.
    - Closes active logs when completing or cancelling.
    """
    if created:
        return

    previous_status = getattr(instance, "_previous_status", None)
    if not previous_status:
        raise ValueError("Previous status check called for new task")
    current_status = instance.status

    match previous_status, current_status:
        case ps, cs if ps == cs:
            return
        case (
            Task.STATUS_TO_DO | Task.STATUS_COMPLETED | Task.STATUS_CANCELLED,
            Task.STATUS_IN_PROGRESS,
        ):
            TaskExecutionLog.objects.create(task=instance)
        case Task.STATUS_IN_PROGRESS, Task.STATUS_COMPLETED:
            active_log = TaskExecutionLog.objects.filter(
                task=instance, end_time__isnull=True, cancelled=False
            ).first()
            if active_log:
                active_log.end_time = timezone.now()
                active_log.performers.set(instance.performers.all())
                active_log.save()
        case Task.STATUS_IN_PROGRESS, Task.STATUS_CANCELLED | Task.STATUS_TO_DO:
            active_log = TaskExecutionLog.objects.filter(
                task=instance, end_time__isnull=True, cancelled=False
            ).first()
            if active_log:
                active_log.cancelled = True
                active_log.save()
