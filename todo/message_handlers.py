from django.core.exceptions import ObjectDoesNotExist
from rest_framework.exceptions import APIException

from .models import User


def handle_user_created(message: dict):
    """
    Handle the creation or retrieval of a User instance based on the provided message.
    """
    event_type = message.get("event_type", "").upper()
    if "ERROR" in event_type:
        error_detail = message.get("error", "No details provided")
        email = message.get("email", "No email provided")
        raise APIException(
            detail=(
                f"The transferred data for user "
                f"{email} was not processed due to an error: {error_detail}"
            ),
            code="user_creation_error",
        )

    user_id = message.get("user_id")
    avatar_url = message.get("avatar_url")

    if not user_id:
        raise APIException(detail="Missing user_id in message", code="missing_user_id")

    try:
        return User.objects.get(id=user_id)
    except ObjectDoesNotExist:
        return User.objects.create(id=user_id, avatar_url=avatar_url)
