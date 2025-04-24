from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed

from core.kafka_utils import KafkaManager
from todo.message_handlers import handle_auth_response


class ExternalAuthBackend:
    @staticmethod
    def authenticate(request):
        """
        Authenticate a user based on the Authorization header.
        Sends an authentication request via Kafka and processes the response.
        Returns a tuple of (user, token) if successful, or None if authentication fails.
        """
        print("Зашло в функцию аутентификации")
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return None

        try:
            token = auth_header.split(" ")[1]
        except IndexError:
            return None

        kafka_manager = KafkaManager()
        request_id = kafka_manager.send_message(
            settings.KAFKA_CORE_TO_AUTH_TOPIC,
            {"event_type": "AUTHENTICATION_REQUEST", "token": token},
        )
        print("Сообщение для аутентификации отправлено")

        try:
            user = kafka_manager.consume_messages(
                topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
                group_id="temp_group",
                message_handler=handle_auth_response,
                expected_request_id=request_id,
            )
        except Exception as e:
            raise AuthenticationFailed(detail=str(e)) from e

        return (user, token) if user else None

    @staticmethod
    def get_user(user_id):
        """
        Retrieve a user instance by its primary key (user_id).
        Returns the user object if found, or None if the user does not exist.
        """
        print("Функция get user...")
        user_model = get_user_model()
        try:
            return user_model.objects.get(pk=user_id)
        except user_model.DoesNotExist:
            return None

    @staticmethod
    def authenticate_header(_request):
        """
        Return the value for the WWW-Authenticate header.
        This is used by DRF to indicate the required authentication scheme.
        """
        return 'Bearer realm="api"'
