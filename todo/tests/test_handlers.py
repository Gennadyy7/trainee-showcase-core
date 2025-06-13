import uuid
from unittest.mock import patch

from django.conf import settings
from rest_framework import status

from todo.tests.conftest import api_client_request


def test_user_registration_handler_creation(
    api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    mock_user_model_creation,
):
    url_name = "user_registration-list"
    http_method = "post"
    user_id = str(uuid.uuid4())
    setup_kafka_consumer_message(
        {
            "user_id": user_id,
            "avatar_url": None,
        }
    )

    data = {"email": "test@example.com", "username": "testuser", "password": "12345678"}

    response = api_client_request(
        api_client,
        url_name,
        http_method,
        data,
    )

    assert response.status_code == status.HTTP_201_CREATED

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "USER_CREATION_REQUEST"
    assert message["email"] == data["email"]
    assert message["username"] == data["username"]
    assert message["password"] == data["password"]

    mock_user_model_creation.objects.create.assert_called_once_with(id=user_id, avatar_url=None)

    response_data = response.json()
    assert response_data["id"] == user_id
    assert response_data["avatar_url"] is None
    assert "email" not in response_data
    assert "password" not in response_data
    assert "username" not in response_data


def test_token_verification_handler_success(
    api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
):
    url_name = "verify-token"
    http_method = "get"
    token = uuid.uuid4()
    url_kwargs = {"token": token}
    test_detail = "Email successfully verified"
    setup_kafka_consumer_message(
        {
            "detail": test_detail,
        }
    )

    response = api_client_request(
        api_client,
        url_name,
        http_method,
        url_kwargs=url_kwargs,
    )

    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "VERIFY_EMAIL_REQUEST"
    assert message["token"] == str(token)

    response_data = response.json()
    assert response_data["detail"] == test_detail


def test_resend_verification_handler_success(
    api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
):
    url_name = "resend-verification"
    http_method = "post"
    test_detail = "Verification email has been resent"

    setup_kafka_consumer_message(
        {
            "detail": test_detail,
        }
    )

    data = {
        "email": "test@example.com",
    }

    response = api_client_request(
        api_client,
        url_name,
        http_method,
        data,
    )

    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "RESEND_VERIFICATION_REQUEST"
    assert message["email"] == data["email"]

    response_data = response.json()
    assert response_data["detail"] == test_detail


def test_login_handler_success(
    api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
):
    url_name = "login-user"
    http_method = "post"
    test_tokens = {
        "access_token": "test-access-token",
        "refresh_token": "test-refresh-token",
        "token_type": "Bearer",
        "detail": "Successfully logged in",
    }
    setup_kafka_consumer_message(test_tokens)

    data = {
        "email": "test@example.com",
        "password": "12345678",
    }
    response = api_client_request(
        api_client,
        url_name,
        http_method,
        data,
    )

    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "LOGIN_REQUEST"
    assert message["email"] == data["email"]
    assert message["password"] == data["password"]

    response_data = response.json()
    assert response_data == test_tokens


def test_refresh_handler_success(
    api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
):
    url_name = "refresh-token"
    http_method = "post"

    test_tokens = {
        "access_token": "new-access-token",
        "refresh_token": "new-refresh-token",
        "token_type": "Bearer",
        "detail": "Tokens successfully refreshed",
    }

    setup_kafka_consumer_message(test_tokens)

    data = {"refresh_token": "test-refresh-token"}
    response = api_client_request(
        api_client,
        url_name,
        http_method,
        data,
    )

    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "TOKEN_REFRESH_REQUEST"
    assert message["refresh_token"] == data["refresh_token"]

    response_data = response.json()
    assert response_data == test_tokens


def test_password_reset_handler_success(
    api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
):
    url_name = "reset-password"
    http_method = "post"
    success_detail = "Password reset link has been sent to your email"
    setup_kafka_consumer_message(
        {
            "detail": success_detail,
        }
    )
    data = {"email": "user@example.com"}
    response = api_client_request(
        api_client,
        url_name,
        http_method,
        data,
    )
    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "PASSWORD_RESET_REQUEST"
    assert message["email"] == data["email"]

    response_data = response.json()
    assert response_data["detail"] == success_detail


def test_password_reset_confirm_handler_success(
    api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
):
    url_name = "reset-password-confirm"
    http_method = "post"
    test_token = uuid.uuid4()
    test_password = "12345678"
    success_detail = "Password has been successfully reset"
    setup_kafka_consumer_message(
        {
            "detail": success_detail,
        }
    )
    url_kwargs = {"token": test_token}
    data = {"new_password": test_password}
    response = api_client_request(
        api_client,
        url_name,
        http_method,
        data,
        url_kwargs,
    )
    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "PASSWORD_RESET_CONFIRM_REQUEST"
    assert message["token"] == str(test_token)
    assert message["new_password"] == test_password

    response_data = response.json()
    assert response_data["detail"] == success_detail


@patch("todo.views.ProjectViewSet.serializer_class.save")
@patch("todo.models.Role.objects")
@patch("todo.models.ProjectUser.objects")
def test_project_create_handler_success(
    project_user_mock,
    role_objects_mock,
    serializer_save_mock,
    authenticated_api_client,
    test_project,
    test_role,
    test_project_user,
    user_mock,
):
    url_name = "project-list"
    http_method = "post"

    data = {
        "name": test_project.name,
        "description": test_project.description,
    }

    serializer_save_mock.return_value = test_project
    role_objects_mock.get_or_create.return_value = (test_role, False)
    project_user_mock.create.return_value = test_project_user

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
    )

    assert response.status_code == status.HTTP_201_CREATED
    serializer_save_mock.assert_called_once_with(created_by=user_mock)
    role_objects_mock.get_or_create.assert_called_once_with(name="admin")
    project_user_mock.create.assert_called_once_with(
        project=test_project, user=user_mock, role=test_role
    )
