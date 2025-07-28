# pylint: disable=missing-function-docstring
import uuid
from datetime import timedelta
from unittest import mock
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.utils import timezone
from rest_framework import status

from todo.models import Permission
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
            "email": "test@example.com",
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

    mock_user_model_creation.objects.create.assert_called_once_with(
        id=user_id, avatar_url=None, email=data["email"]
    )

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


@patch("todo.views.ProjectViewSet.serializer_class")
@patch("todo.views.ProjectViewSet.get_object")
def test_project_update_handler_success(
    get_object_mock,
    serializer_class_mock,
    authenticated_api_client,
    test_project,
    test_role,  # pylint: disable=unused-argument
    test_project_user,  # pylint: disable=unused-argument
    user_mock,
):
    url_name = "project-detail"
    http_method = "put"
    project_id = uuid.uuid4()
    url_kwargs = {"pk": project_id}

    get_object_mock.return_value = test_project

    serializer_instance = serializer_class_mock.return_value
    serializer_instance.save.return_value = test_project

    data = {
        "name": "Updated Project Name",
        "description": "Updated Description",
    }

    serializer_instance.data = data | {
        "id": str(project_id),
        "created_by": str(user_mock.id),
        "logo_url": None,
    }

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
        url_kwargs,
    )

    assert response.status_code == status.HTTP_200_OK

    get_object_mock.assert_called_once()

    serializer_class_mock.assert_called_once_with(
        test_project,
        data=data,
        partial=False,
        context=mock.ANY,
    )
    serializer_instance.is_valid.assert_called_once()
    serializer_instance.save.assert_called_once()


@patch("todo.models.Project.objects")
@patch("todo.views.ProjectViewSet.serializer_class")
def test_project_list_handler(
    serializer_class_mock,
    project_objects_mock,
    authenticated_api_client,
    user_mock,
    test_project,
):
    url_name = "project-list"
    http_method = "get"

    project_queryset_mock = MagicMock()
    project_queryset_mock.all.return_value = [test_project]
    project_objects_mock.filter.return_value.distinct.return_value = [test_project]
    project_objects_mock.all.return_value = [test_project]

    serializer_instance = serializer_class_mock.return_value
    serializer_instance.data = {
        "id": test_project.id,
        "name": test_project.name,
        "description": test_project.description,
        "created_by": str(user_mock.id),
        "logo_url": None,
    }

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
    )

    assert response.status_code == status.HTTP_200_OK

    project_objects_mock.filter.assert_called_once_with(
        projectuser__user=user_mock, projectuser__role__permissions__action=Permission.READ
    )
    project_objects_mock.filter.return_value.distinct.assert_called_once()

    response_data = response.json()
    assert "next" in response_data
    assert "previous" in response_data
    assert "count" in response_data
    assert response_data["results"]["id"] == str(test_project.id)
    assert response_data["results"]["name"] == test_project.name


@patch("todo.views.ProjectViewSet.get_object")
@patch("todo.models.Project.save")
def test_upload_logo_handler_success(
    save_mock,
    get_object_mock,
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    test_project,
):
    url_name = "project-detail"
    http_method = "post"
    project_id = test_project.id
    url_kwargs = {"pk": project_id}
    url_action_suffix = "logo/upload"
    content_type = "image/png"
    upload_url = "https://s3.upload.url"
    expires_at = "2023-01-01T00:00:00Z"
    s3_key = f"project_logos/{project_id}/logo.png"

    get_object_mock.return_value = test_project

    setup_kafka_consumer_message(
        {"upload_url": upload_url, "expires_at": expires_at, "s3_key": s3_key}
    )

    data = {"content_type": content_type}

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
        url_kwargs,
        url_action_suffix,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"upload_url": upload_url, "expires_at": expires_at}

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once_with(
        settings.KAFKA_CORE_TO_FILE_TOPIC,
        {
            "event_type": "UPLOAD_URL_REQUEST",
            "file_type": "project_logo",
            "associated_id": str(project_id),
            "content_type": content_type,
        },
    )

    expected_public_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"
    assert test_project.logo_url == expected_public_url
    save_mock.assert_called_once()


@patch("todo.views.ProjectViewSet.get_object")
@patch("todo.models.Project.save")
def test_delete_logo_handler_success(
    save_mock,
    get_object_mock,
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    test_project,
):
    url_name = "project-detail"
    http_method = "delete"
    project_id = test_project.id
    url_kwargs = {"pk": project_id}
    url_action_suffix = "logo/delete"
    s3_key = "logo.png"
    test_project.logo_url = (
        f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}"
        f"/{s3_key}project_logos/{project_id}/{s3_key}"
    )

    get_object_mock.return_value = test_project

    setup_kafka_consumer_message({"status": "success"})

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        url_kwargs=url_kwargs,
        url_action_suffix=url_action_suffix,
    )

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert test_project.logo_url is None

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once_with(
        settings.KAFKA_CORE_TO_FILE_TOPIC,
        {
            "event_type": "DELETE_FILE_REQUEST",
            "file_type": "project_logo",
            "associated_id": str(project_id),
            "s3_key": s3_key,
        },
    )
    save_mock.assert_called_once()


@patch("todo.models.ProjectUser.objects")
@patch("todo.views.TaskViewSet.serializer_class")
def test_task_create_handler_success(
    serializer_class_mock,
    project_user_objects_mock,  # pylint: disable=unused-argument
    authenticated_api_client,
    user_mock,
    test_project,
    test_task,
    mock_permission_project,  # pylint: disable=unused-argument
):
    url_name = "task-list"
    http_method = "post"

    serializer_instance = serializer_class_mock.return_value
    serializer_instance.data = {
        "id": test_task.id,
        "title": test_task.title,
        "description": test_task.description,
    }

    data = {
        "title": test_task.title,
        "description": test_task.description,
        "project": test_project.id,
        "performers": [str(user_mock.id)],
        "deadline": "2023-12-31 23:59",
    }

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
    )

    assert response.status_code == status.HTTP_201_CREATED

    serializer_instance.save.assert_called_once_with(
        created_by=user_mock,
    )

    response_data = response.json()
    assert response_data["id"] == str(test_task.id)
    assert response_data["title"] == test_task.title
    assert response_data["description"] == test_task.description


@patch("todo.views.TaskViewSet.get_queryset")
@patch("todo.views.TaskViewSet.serializer_class")
def test_task_list_handler(
    serializer_class_mock,
    get_queryset_mock,
    authenticated_api_client,
    user_mock,  # pylint: disable=unused-argument
    test_project,
    test_task,
    mock_permission_project,  # pylint: disable=unused-argument
):
    url_name = "task-list"
    http_method = "get"

    queryset_mock = MagicMock()
    queryset_mock.all.return_value = [test_task]

    qs_mock = MagicMock()
    qs_mock.count.return_value = 1
    qs_mock.__iter__.return_value = iter([test_task])

    get_queryset_mock.return_value = qs_mock

    serializer_instance = serializer_class_mock.return_value
    serializer_instance.data = {
        "id": str(test_task.id),
        "title": test_task.title,
        "description": test_task.description,
        "status": test_task.status,
        "priority": test_task.priority,
        "project": str(test_project.id),
    }

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
    )

    assert response.status_code == status.HTTP_200_OK

    get_queryset_mock.assert_called_once()

    response_data = response.json()
    assert "count" in response_data
    assert "next" in response_data
    assert "previous" in response_data
    assert "results" in response_data

    task_data = response_data["results"]
    assert task_data["id"] == str(test_task.id)
    assert task_data["title"] == test_task.title
    assert task_data["description"] == test_task.description


@patch("todo.views.TaskViewSet.get_object")
@patch("todo.models.Role.permissions")
@patch("todo.views.hasattr")
@patch("todo.models.Attachment.objects")
def test_upload_attachment_handler_success(
    attachment_objects,
    hasattr_mock,
    role_permissions_mock,
    get_object_mock,
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    test_task,
    mock_permission_task,  # pylint: disable=unused-argument
    mock_permission_project,  # pylint: disable=unused-argument
    mock_permission_project_user,  # pylint: disable=unused-argument
):
    url_name = "task-detail"
    http_method = "post"
    task_id = test_task.id
    url_kwargs = {"pk": task_id}
    url_action_suffix = "attachment/upload"
    content_type = "application/pdf"
    upload_url = "https://s3.upload.url"
    expires_at = "2023-01-01T00:00:00Z"
    s3_key = f"task_attachments/{task_id}/document.pdf"

    get_object_mock.return_value = test_task

    role_permissions_mock.filter.return_value = MagicMock()
    hasattr_mock.return_value = False
    attachment_objects.create = MagicMock()

    setup_kafka_consumer_message(
        {"upload_url": upload_url, "expires_at": expires_at, "s3_key": s3_key}
    )

    data = {"content_type": content_type}

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
        url_kwargs,
        url_action_suffix,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"upload_url": upload_url, "expires_at": expires_at}

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once_with(
        settings.KAFKA_CORE_TO_FILE_TOPIC,
        {
            "event_type": "UPLOAD_URL_REQUEST",
            "file_type": "task_attachment",
            "associated_id": str(task_id),
            "content_type": content_type,
        },
    )

    expected_public_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"
    attachment_objects.create.assert_called_once_with(
        task=test_task,
        file_url=expected_public_url,
    )


@patch("todo.views.TaskViewSet.get_object")
@patch("todo.views.hasattr")
@patch("todo.models.Task.attachment")
def test_delete_attachment_handler_success(
    task_attachment,
    hasattr_mock,
    get_object_mock,
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    test_task,
):
    url_name = "task-detail"
    http_method = "delete"
    task_id = test_task.id
    url_kwargs = {"pk": task_id}
    url_action_suffix = "attachment/delete"
    s3_key = "document.pdf"
    public_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"

    task_attachment.file_url = public_url
    get_object_mock.return_value = test_task
    hasattr_mock.return_value = True

    setup_kafka_consumer_message({"status": "success"})

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        url_kwargs=url_kwargs,
        url_action_suffix=url_action_suffix,
    )

    assert response.status_code == status.HTTP_204_NO_CONTENT

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once_with(
        settings.KAFKA_CORE_TO_FILE_TOPIC,
        {
            "event_type": "DELETE_FILE_REQUEST",
            "file_type": "task_attachment",
            "associated_id": str(task_id),
            "s3_key": s3_key,
        },
    )


@patch("todo.views.RoleViewSet.get_object")
@patch("todo.views.RoleViewSet.serializer_class")
def test_role_update_handler_success(
    serializer_class_mock,
    get_object_mock,
    authenticated_api_client,
    test_role,
    user_mock,
):
    url_name = "role-detail"
    http_method = "put"
    role_id = uuid.uuid4()
    permission1_id, permission2_id = uuid.uuid4(), uuid.uuid4()
    url_kwargs = {"pk": role_id}

    test_role.id = role_id
    get_object_mock.return_value = test_role

    user_mock.is_superuser = True

    serializer_instance = serializer_class_mock.return_value

    data = {
        "name": "Updated Role",
        "permissions": [permission1_id, permission2_id],
    }

    serializer_instance.data = {
        "id": str(test_role.id),
        "name": data["name"],
        "permissions": data["permissions"],
    }

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
        url_kwargs=url_kwargs,
    )

    assert response.status_code == status.HTTP_200_OK
    get_object_mock.assert_called_once()

    response_data = response.json()
    assert response_data["name"] == "Updated Role"
    assert set(response_data["permissions"]) == {str(permission1_id), str(permission2_id)}


@patch("todo.models.Role.permissions")
@patch("todo.views.InvitationViewSet.serializer_class")
def test_invitation_create_handler_success(
    serializer_class_mock,
    role_permissions_mock,  # pylint: disable=unused-argument
    authenticated_api_client,
    user_mock,
    test_project,
    test_role,
    test_invitation,
    mock_permission_project,  # pylint: disable=unused-argument
    mock_permission_project_user,  # pylint: disable=unused-argument
):
    url_name = "invitation-list"
    http_method = "post"

    test_role.id = uuid.uuid4()
    test_invitation.id = uuid.uuid4()

    serializer_instance = serializer_class_mock.return_value

    data = {
        "invited_user": user_mock.id,
        "project": test_project.id,
        "role": test_role.id,
    }

    serializer_instance.data = {
        "id": str(test_invitation.id),
        "invited_user": data["invited_user"],
        "project": data["project"],
        "role": data["role"],
    }

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
    )

    assert response.status_code == status.HTTP_201_CREATED

    response_data = response.json()
    assert response_data["id"] == str(test_invitation.id)
    assert "project" in response_data
    assert "role" in response_data
    assert response_data["invited_user"] == str(user_mock.id)


@patch("todo.views.InvitationViewSet.filter_queryset")
@patch("rest_framework.generics.get_object_or_404")
@patch("todo.models.ProjectUser.objects")
def test_invitation_accept_handler_success(
    project_user_objects_mock,
    get_object_or_404_mock,
    invitation_filter_queryset,
    authenticated_api_client,
    test_invitation,
    user_mock,
):
    url_name = "invitation-detail"
    http_method = "post"
    test_token = str(uuid.uuid4())
    invitation_id = uuid.uuid4()
    test_invitation.id = invitation_id
    test_invitation.token = test_token
    url_kwargs = {"pk": invitation_id}
    url_action_suffix = "accept"

    invitation_filter_queryset.return_value = [test_invitation]
    test_invitation.invited_user = user_mock
    test_invitation.expires_at = timezone.now() + timedelta(days=1)
    test_invitation.save = MagicMock()
    get_object_or_404_mock.return_value = test_invitation
    project_user_objects_mock.create = MagicMock()

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        url_kwargs=url_kwargs,
        url_action_suffix=url_action_suffix,
        data={"token": test_token},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data == {"status": "Invitation accepted"}

    get_object_or_404_mock.assert_called_once()

    project_user_objects_mock.create.assert_called_once_with(
        user=test_invitation.invited_user,
        project=test_invitation.project,
        role=test_invitation.role,
    )


@patch("todo.views.UserRegistrationSerializer")
def test_user_list_success(
    user_registration_serializer_mock,
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    user_mock,
):
    url_name = "user-list"
    http_method = "get"

    user_mock.is_superuser = False

    user_data_kafka = {
        "id": str(user_mock.id),
        "email": "test@example.com",
        "username": "testuser",
        "created_at": "2023-01-01T00:00:00Z",
        "is_active": True,
        "is_superuser": user_mock.is_superuser,
        "confirmed_at": None,
        "last_login": None,
    }
    user_data_db = {
        "id": str(user_mock.id),
        "avatar_url": None,
        "is_staff": user_mock.is_staff,
    }

    kafka_users_data = [user_data_kafka]
    db_users_data = [user_data_db]

    serializer_instance = user_registration_serializer_mock.return_value
    serializer_instance.data = db_users_data

    setup_kafka_consumer_message(
        {
            "users": kafka_users_data,
            "page": 1,
            "size": 10,
            "total": 1,
        }
    )

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
    )

    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "GET_USERS_REQUEST"

    response_data = response.json()
    assert "users" in response_data
    assert "page" in response_data


@patch("todo.views.UserViewSet.get_object")
@patch("todo.serializers.UserUpdateSerializer.save")
@patch("todo.models.User.objects.get")
def test_user_update_success(
    user_objects_get,
    user_update_serializer_save,  # pylint: disable=unused-argument
    get_object_mock,
    authenticated_api_client,
    mock_kafka_manager,
    user_mock,
    setup_kafka_consumer_message,
):
    url_name = "user-detail"
    http_method = "put"
    user_id = str(user_mock.id)
    url_kwargs = {"pk": user_id}
    user_mock.is_superuser = False

    get_object_mock.return_value = user_mock
    user_objects_get.return_value = user_mock

    data = {
        "username": "Updated Username",
    }

    user_data_kafka = {
        "id": str(user_mock.id),
        "email": "test@example.com",
        "username": data["username"],
        "created_at": "2023-01-01T00:00:00Z",
        "is_active": True,
        "is_superuser": user_mock.is_superuser,
        "confirmed_at": None,
        "last_login": None,
    }

    setup_kafka_consumer_message(user_data_kafka)

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data,
        url_kwargs=url_kwargs,
    )

    assert response.status_code == status.HTTP_200_OK

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "UPDATE_USER_REQUEST"
    assert message["user_id"] == user_id
    assert message["username"] == data["username"]


@patch("todo.views.UserViewSet.get_object")
def test_user_destroy_success(
    get_object_mock,
    authenticated_api_client,
    mock_kafka_manager,
    user_mock,
    setup_kafka_consumer_message,
):
    url_name = "user-detail"
    http_method = "delete"
    user_id = str(user_mock.id)
    url_kwargs = {"pk": user_id}

    get_object_mock.return_value = user_mock

    setup_kafka_consumer_message({"status": "success"})

    user_mock.delete = MagicMock()

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        url_kwargs=url_kwargs,
    )

    assert response.status_code == status.HTTP_204_NO_CONTENT

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_AUTH_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "DELETE_USER_REQUEST"
    assert message["user_id"] == user_id

    user_mock.delete.assert_called_once()


def test_upload_avatar_success(
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    user_mock,
):
    url_name = "user-list"
    http_method = "post"
    content_type = "image/png"
    upload_url = "https://s3.upload.example.com/avatar"
    expires_at = "2023-01-01T00:00:00Z"
    s3_key = "user123.png"
    url_action_suffix = "me/avatar/upload"

    kafka_response = {
        "upload_url": upload_url,
        "expires_at": expires_at,
        "s3_key": s3_key,
    }
    setup_kafka_consumer_message(kafka_response)

    user_mock.avatar_url = None
    user_mock.save = MagicMock()

    data = {"content_type": content_type}

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        data=data,
        url_action_suffix=url_action_suffix,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "upload_url": upload_url,
        "expires_at": expires_at,
    }

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_FILE_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "UPLOAD_URL_REQUEST"
    assert message["file_type"] == "avatar"
    assert message["associated_id"] == str(user_mock.id)
    assert message["content_type"] == content_type

    expected_avatar_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"
    user_mock.save.assert_called_once()
    assert user_mock.avatar_url == expected_avatar_url


def test_delete_avatar_success(
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    user_mock,
):
    url_name = "user-list"
    http_method = "delete"
    url_action_suffix = "me/avatar/delete"
    s3_key = "user123.png"
    avatar_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"

    user_mock.avatar_url = avatar_url
    user_mock.save = MagicMock()

    setup_kafka_consumer_message({"status": "success"})

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        url_action_suffix=url_action_suffix,
    )

    assert response.status_code == status.HTTP_204_NO_CONTENT

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_FILE_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "DELETE_FILE_REQUEST"
    assert message["file_type"] == "avatar"
    assert message["associated_id"] == str(user_mock.id)
    assert message["s3_key"] == s3_key

    user_mock.save.assert_called_once_with(update_fields=["avatar_url"])
    assert user_mock.avatar_url is None


@patch("django.db.models.query.QuerySet.values_list")
def test_get_user_project_stats_success(
    values_list_mock,
    authenticated_api_client,
    mock_kafka_manager,
    setup_kafka_consumer_message,
    user_mock,
    test_project,
):
    url_name = "user-list"
    http_method = "get"
    url_action_suffix = "me/stats"
    project_id = test_project.id

    values_list_mock.return_value = [project_id]

    kafka_response = {
        "user_id": str(user_mock.id),
        "project_count": 3,
        "weekly_completed": 5,
        "avg_completion_time": 12.5,
        "projects": [{"project_id": str(project_id), "completed_tasks": 10, "pending_tasks": 2}],
    }
    setup_kafka_consumer_message(kafka_response)

    response = api_client_request(
        authenticated_api_client,
        url_name,
        http_method,
        url_action_suffix=url_action_suffix,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == kafka_response

    kafka_instance = mock_kafka_manager.return_value
    kafka_instance.send_message.assert_called_once()

    call_args = kafka_instance.send_message.call_args
    assert call_args[0][0] == settings.KAFKA_CORE_TO_ANALYTICS_TOPIC
    message = call_args[0][1]
    assert message["event_type"] == "REQUEST_USER_PROJECT_STATS"
    assert message["user_id"] == str(user_mock.id)
    assert message["project_ids"] == [str(project_id)]

    values_list_mock.assert_called_once_with("id", flat=True)
