from django.apps import apps
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.signals import post_migrate, pre_save
from django.dispatch import receiver

from todo.models import Permission, Task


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
