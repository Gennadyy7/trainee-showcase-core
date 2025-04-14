# pylint: disable=missing-function-docstring
import requests  # type: ignore
from django.conf import settings
from django.contrib.auth import get_user_model


class ExternalAuthBackend:
    @staticmethod
    def authenticate(_request, token=None):
        try:
            response = requests.get(
                f"{settings.AUTH_SERVICE_URL}{settings.USERS_ME_PATH}",
                headers={"Authorization": f"Bearer {token}"},
                timeout=5,
            )
            response.raise_for_status()
            user_data = response.json()
            print(f"User data received: {user_data}")
            user_model = get_user_model()
            return user_model.objects.get_or_create(
                id=user_data["id"],
            )[0]
        except requests.exceptions.RequestException as e:
            print(f"Auth service error: {str(e)}")
            return None

    @staticmethod
    def get_user(user_id):
        user_model = get_user_model()
        try:
            return user_model.objects.get(pk=user_id)
        except user_model.DoesNotExist:
            return None
