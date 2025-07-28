# pylint: disable=missing-function-docstring
import json
import types
import uuid
from unittest.mock import MagicMock

import pytest
from confluent_kafka import Consumer
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from django.urls import reverse
from rest_framework.test import APIClient

from core.kafka_utils import KafkaManager
from todo.models import Invitation, Project, ProjectUser, Role, Task, User

REQUEST_ID = "test-request-id"


def api_client_request(
    client, url_name, http_method, data=None, url_kwargs=None, url_action_suffix=None
):
    if url_kwargs:
        base_url = reverse(url_name, kwargs=url_kwargs)
    else:
        base_url = reverse(url_name)

    if url_action_suffix:
        url = f"{base_url.rstrip('/')}/{url_action_suffix.strip('/')}/"
    else:
        url = base_url

    method = getattr(client, http_method.lower())
    return method(url, data=data, format="json")


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user_mock():
    user_mock = User()
    user_mock.id = uuid.uuid4()
    user_mock.is_superuser = None
    return user_mock


@pytest.fixture
def token_mock():
    token_mock = MagicMock()
    return token_mock


@pytest.fixture
def authenticated_api_client(api_client, user_mock, token_mock):
    api_client.force_authenticate(user_mock, token_mock)
    return api_client


@pytest.fixture
def mock_kafka_manager(mocker):
    original_consume_messages = KafkaManager.consume_messages

    class MockKafkaManager(KafkaManager):
        send_message = MagicMock(return_value=REQUEST_ID)
        _initialize = MagicMock()

    mock_class = MagicMock(spec=KafkaManager)
    instance = MockKafkaManager()
    instance.consume_messages = types.MethodType(original_consume_messages, instance)
    mock_class.return_value = instance

    mocker.patch("todo.views.KafkaManager", mock_class)
    mocker.patch("todo.kafka_helper.KafkaManager", mock_class)
    mocker.patch("todo.serializers.KafkaManager", mock_class)
    mocker.patch("core.backends.KafkaManager", mock_class)
    return mock_class


@pytest.fixture
def mock_kafka_consumer(mocker):
    kafka_consumer_mock = MagicMock(spec=Consumer)
    kafka_consumer_mock.commit = MagicMock()
    mocker.patch("core.kafka_utils.KafkaManager.get_consumer", return_value=kafka_consumer_mock)
    return kafka_consumer_mock


@pytest.fixture
def mock_kafka_consumer_message_content(mock_kafka_consumer):
    mock_msg = MagicMock()
    mock_msg.error.return_value = None
    mock_msg.value.return_value.decode = message_content = MagicMock()
    mock_kafka_consumer.poll.return_value = mock_msg
    return message_content


@pytest.fixture
def setup_kafka_consumer_message(mock_kafka_consumer_message_content):
    def _setup(payload):
        mock_kafka_consumer_message_content.return_value = json.dumps(
            payload | {"request_id": REQUEST_ID}
        )

    return _setup


@pytest.fixture
def mock_user_model_creation(mocker):
    user_model_mock = MagicMock()
    user_model_mock.objects = objects_mock = MagicMock()

    def exception_throwing(*_args, **_kwargs):
        raise ObjectDoesNotExist

    objects_mock.get.side_effect = exception_throwing
    objects_mock.create.side_effect = (
        lambda **kwargs: get_user_model()(  # pylint: disable=unnecessary-lambda
            **kwargs  # pylint: disable=unnecessary-lambda
        )
    )  # pylint: disable=unnecessary-lambda
    mocker.patch("todo.message_handlers.get_user_model", return_value=user_model_mock)
    return user_model_mock


@pytest.fixture
def test_project():
    project = Project(
        name="Test Project",
        description="Test Description",
    )
    project.id = uuid.uuid4()
    return project


@pytest.fixture
def test_role():
    role = Role(name="Test Role")
    return role


@pytest.fixture
def test_project_user(test_project, user_mock, test_role):
    return ProjectUser(
        project=test_project,
        user=user_mock,
        role=test_role,
    )


@pytest.fixture
def test_task(test_project):
    task = Task(
        title="Test Task",
        description="Test Description",
        project=test_project,
    )
    return task


@pytest.fixture
def test_invitation(test_project, test_role, user_mock):
    invitation = Invitation(project=test_project, role=test_role, invited_user=user_mock)
    return invitation


@pytest.fixture
def mock_permission_project(test_project, mocker):
    mocker.patch("todo.models.Project.objects.get", return_value=test_project)


@pytest.fixture
def mock_permission_task(test_task, mocker):
    mocker.patch("todo.models.Task.objects.get", return_value=test_task)


@pytest.fixture
def mock_permission_project_user(test_project_user, mocker):
    mocker.patch("todo.models.ProjectUser.objects.get", return_value=test_project_user)
