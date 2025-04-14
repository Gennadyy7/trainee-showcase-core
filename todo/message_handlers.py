from django.core.exceptions import ObjectDoesNotExist

from .models import User


def handle_user_created(message: dict):
    """
    Handle the creation or retrieval of a User instance based on the provided message.
    """
    user_id = message.get("user_id")
    avatar_url = message.get("avatar_url")

    if not user_id:
        raise ValueError("Missing user_id in message")

    try:
        return User.objects.get(id=user_id)
    except ObjectDoesNotExist:
        return User.objects.create(id=user_id, avatar_url=avatar_url)
