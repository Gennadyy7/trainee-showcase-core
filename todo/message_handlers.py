from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.exceptions import APIException, AuthenticationFailed


class MessageHandler:
    @staticmethod
    def handle_error_event(message: dict, error_code: str) -> None:
        """
        Handle error events by checking the event_type and raising an APIException if needed.
        """
        event_type = message.get("event_type", "").upper()
        if "ERROR" in event_type:
            error_detail = message.get("error", "No details provided")
            raise APIException(
                detail=f"The transferred data was not processed due to an error: {error_detail}",
                code=error_code,
            )

    @staticmethod
    def handle_user_created(message: dict):
        """
        Handle the creation or retrieval of a User instance based on the provided message.
        """
        MessageHandler.handle_error_event(message, error_code="user_creation_error")
        user_id = message.get("user_id")
        email = message.get("email")
        avatar_url = message.get("avatar_url")
        if not user_id:
            raise APIException(detail="Missing user_id in message", code="missing_user_id")
        if not email:
            raise APIException(detail="Missing email in message", code="missing_email")
        user_model = get_user_model()
        try:
            return user_model.objects.get(id=user_id)
        except ObjectDoesNotExist:
            return user_model.objects.create(id=user_id, avatar_url=avatar_url, email=email)

    @staticmethod
    def handle_token_verification_result(message: dict):
        """
        Handle the result of token verification based on the provided message.
        """
        MessageHandler.handle_error_event(message, error_code="token_verification_error")
        detail = message.get("detail", "The token verification process did not return any errors.")
        return detail

    @staticmethod
    def handle_login_result(message: dict):
        """
        Handle the result of a login request and return authentication tokens.
        """
        MessageHandler.handle_error_event(message, error_code="authorization_error")
        detail = message.get("detail", "The authorization process did not return any errors.")
        return {
            "access_token": message.get("access_token"),
            "refresh_token": message.get("refresh_token"),
            "token_type": message.get("token_type"),
            "detail": detail,
        }

    @staticmethod
    def handle_refresh_result(message: dict):
        """
        Handle the result of a token refresh request and return updated tokens.
        """
        MessageHandler.handle_error_event(message, error_code="token_refresh_error")
        detail = message.get("detail", "The token refreshing process did not return any errors.")
        return {
            "access_token": message.get("access_token"),
            "refresh_token": message.get("refresh_token"),
            "token_type": message.get("token_type"),
            "detail": detail,
        }

    @staticmethod
    def handle_password_reset_initialization_result(message: dict):
        """Handle password reset initialization result."""
        MessageHandler.handle_error_event(
            message, error_code="password_reset_initialization_error"
        )
        detail = message.get(
            "detail", "The password reset initialization process did not return any errors."
        )
        return {
            "detail": detail,
        }

    @staticmethod
    def handle_password_reset_confirm_result(message: dict):
        """
        Handle the result of a password reset confirmation request.
        """
        MessageHandler.handle_error_event(message, error_code="password_reset_confirm_error")
        detail = message.get(
            "detail", "The password reset confirm process did not return any errors."
        )
        return {
            "detail": detail,
        }

    @staticmethod
    def handle_resend_verification_result(message: dict):
        """
        Handle the result of a resend verification request.
        """
        MessageHandler.handle_error_event(message, error_code="resend_verification_error")
        detail = message.get(
            "detail", "The resending the verification letter process did not return any errors."
        )
        return {
            "detail": detail,
        }

    @staticmethod
    def handle_auth_response(message: dict):
        """
        Handle the response from an external authentication service.
        Verifies the user_id and retrieves or creates the corresponding User object.
        """
        MessageHandler.handle_error_event(message, error_code="authentication_error")
        user_id = message.get("user_id")
        if not user_id:
            raise AuthenticationFailed(detail="Missing user_id in auth response")
        user_model = get_user_model()
        try:
            user = user_model.objects.get(id=user_id)
        except user_model.DoesNotExist as e:
            raise AuthenticationFailed(detail="User not found in local database") from e
        user.is_superuser = message.get("is_superuser", False)
        return user

    @staticmethod
    def parse_user_data_from_message(raw_user_data: dict):
        """Extract and return user data fields from the raw message."""
        return {
            "email": raw_user_data.get("email"),
            "username": raw_user_data.get("username"),
            "created_at": raw_user_data.get("created_at"),
            "is_active": raw_user_data.get("is_active"),
            "is_superuser": raw_user_data.get("is_superuser"),
            "confirmed_at": raw_user_data.get("confirmed_at"),
            "last_login": raw_user_data.get("last_login"),
        }

    @staticmethod
    def handle_get_user_result(message: dict):
        """
        Handle the result of a 'GET_USER' request and return user details.
        """
        MessageHandler.handle_error_event(message, error_code="get_user_error")
        return MessageHandler.parse_user_data_from_message(message)

    @staticmethod
    def handle_get_users_result(message: dict):
        """
        Handle the result of a 'GET_USERS_REQUEST' and return paginated user data.
        """
        MessageHandler.handle_error_event(message, error_code="get_users_error")
        users = message.get("users", [])
        page = message.get("page")
        size = message.get("size")
        total = message.get("total")
        if not isinstance(users, list):
            raise ValueError("Invalid or missing 'users' field in the message")
        if page is None or size is None or total is None:
            raise ValueError("Missing pagination metadata (page, size, total) in the message")
        return {
            "users": [
                MessageHandler.parse_user_data_from_message(user) | {"id": user.get("id")}
                for user in users
            ],
            "page": page,
            "size": size,
            "total": total,
        }

    @staticmethod
    def handle_update_user_result(message: dict):
        """
        Handle the result of an 'UPDATE_USER' request and return updated user details.
        """
        MessageHandler.handle_error_event(message, error_code="update_user_error")
        return MessageHandler.parse_user_data_from_message(message)

    @staticmethod
    def handle_delete_user_result(message: dict):
        """
        Handle the result of a 'DELETE_USER_REQUEST' and validate the deletion process.
        """
        MessageHandler.handle_error_event(message, error_code="delete_user_error")

    @staticmethod
    def handle_generate_upload_url_result(message: dict):
        """
        Handle the result of generating an upload URL and return its details.
        """
        MessageHandler.handle_error_event(message, error_code="generate_upload_url_error")
        return {
            "upload_url": message.get("upload_url"),
            "expires_at": message.get("expires_at"),
            "s3_key": message.get("s3_key"),
        }

    @staticmethod
    def handle_delete_file_result(message: dict):
        """
        Handle the result of file deletion.
        """
        MessageHandler.handle_error_event(message, error_code="delete_file_error")

    @staticmethod
    def handle_get_user_project_stats_result(message: dict):
        """Handle and return user project stats from message."""
        MessageHandler.handle_error_event(message, error_code="get_user_project_stats_error")
        return {
            "user_id": message.get("user_id"),
            "project_count": message.get("project_count"),
            "weekly_completed": message.get("weekly_completed"),
            "avg_completion_time": message.get("avg_completion_time"),
            "projects": message.get("projects"),
        }
