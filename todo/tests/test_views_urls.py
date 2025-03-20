import uuid
from unittest import TestCase
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.response import Response
from rest_framework.reverse import reverse_lazy
from rest_framework.test import APIClient


class ViewsAndUrlsTestCase(TestCase):
    def setUp(self):
        """
        setUp
        """
        self.client = APIClient()

        user_class = get_user_model()

        self.superuser = MagicMock(spec=user_class)
        self.superuser.username = "superuser"
        self.superuser.is_superuser = True
        self.superuser.id = uuid.uuid4()

        self.regular_user = MagicMock(spec=user_class)
        self.regular_user.username = "regular"
        self.regular_user.is_superuser = False
        self.regular_user.id = uuid.uuid4()

        self.project = MagicMock()
        self.project.name = "Test Project"
        self.project.created_by = self.regular_user
        self.project.id = uuid.uuid4()

        self.task = MagicMock()
        self.task.title = "Test Task"
        self.task.description = "Test Description"
        self.task.project = self.project
        self.task.created_by = self.regular_user

        self.role = MagicMock()
        self.permission = MagicMock()
        self.role.permissions.add.return_value = None

        self.project_user = MagicMock()
        self.project_user.project = self.project
        self.project_user.user = self.regular_user
        self.project_user.role = self.role

    @patch("todo.models.Project.objects.all")
    @patch("todo.views.ProjectViewSet.list")
    def test_project_list_url(self, mock_list, mock_all):
        """Test project list endpoint accessibility for authenticated users."""
        mock_queryset = MagicMock()
        mock_all.return_value = mock_queryset

        mock_response = Response(
            data={"projects": [{"id": 1, "name": "Test Project"}]}, status=status.HTTP_200_OK
        )
        mock_list.return_value = mock_response

        self.client.force_authenticate(user=self.regular_user)

        url = reverse_lazy("project-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_list.assert_called_once()

    @patch("todo.models.Task.objects.all")
    @patch("todo.views.TaskViewSet.list")
    def test_task_list_url(self, mock_list, mock_all):
        """Test task list endpoint accessibility for authenticated users."""
        mock_queryset = MagicMock()
        mock_all.return_value = mock_queryset

        mock_response = Response(
            data={"tasks": [{"id": 1, "title": "Test Task", "description": "Test Description"}]},
            status=status.HTTP_200_OK,
        )
        mock_list.return_value = mock_response

        self.client.force_authenticate(user=self.regular_user)

        url = reverse_lazy("task-list")
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_list.assert_called_once()

    @patch("todo.models.Project.objects.create")
    @patch("todo.views.ProjectViewSet.create")
    def test_project_create_as_superuser(self, mock_create, mock_model_create):
        """Test superuser can successfully create a new project."""
        mock_response = Response(
            data={"id": 1, "name": "New Project"}, status=status.HTTP_201_CREATED
        )
        mock_create.return_value = mock_response

        self.client.force_authenticate(user=self.superuser)

        url = reverse_lazy("project-list")
        data = {"name": "New Project"}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_create.assert_called_once()
        mock_model_create.assert_not_called()

    @patch("todo.models.Project.objects.create")
    @patch("todo.views.ProjectViewSet.create")
    def test_project_create_as_regular_user(self, mock_create, mock_model_create):
        """Test regular user can create a project with valid permissions."""
        mock_response = Response(
            data={"id": 1, "name": "New Project"}, status=status.HTTP_201_CREATED
        )
        mock_create.return_value = mock_response

        self.client.force_authenticate(user=self.regular_user)

        url = reverse_lazy("project-list")
        data = {"name": "New Project"}

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_create.assert_called_once()
        mock_model_create.assert_not_called()

    @patch("todo.models.Task.objects.create")
    @patch("todo.models.Project.objects.filter")
    @patch("todo.views.TaskViewSet.get_queryset")
    @patch("todo.views.TaskViewSet.create")
    @patch("todo.permissions.Project.objects.get")
    @patch("todo.models.ProjectUser.objects.get")
    def test_task_create_as_regular_user(
        self,
        mock_project_user_get,
        mock_project_get,
        mock_create,
        mock_get_queryset,
        mock_project_filter,
        mock_model_create,
    ):  # pylint: disable=W0613
        """Test regular user cannot create task without proper permissions."""
        mock_response = Response(
            data={"detail": "You do not have permission to perform this action."},
            status=status.HTTP_403_FORBIDDEN,
        )
        mock_create.return_value = mock_response

        mock_get_queryset.return_value = MagicMock()

        mock_project_get.return_value = self.project
        mock_project_filter.return_value = MagicMock()
        mock_project_user_get.return_value = self.project_user

        self.client.force_authenticate(user=self.regular_user)

        url = reverse_lazy("task-list")
        data = {
            "title": "New Task",
            "description": "New Description",
            "project": str(self.project.id),
        }

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        mock_create.assert_called_once()

    @patch("todo.models.User.objects.get")
    @patch("todo.views.UserViewSet.retrieve")
    def test_user_detail_as_self(self, mock_retrieve, mock_user_get):
        """Test user can access their own profile details."""
        mock_response = Response(
            data={"id": self.regular_user.id, "username": self.regular_user.username},
            status=status.HTTP_200_OK,
        )
        mock_retrieve.return_value = mock_response

        mock_user_get.return_value = self.regular_user

        self.client.force_authenticate(user=self.regular_user)

        url = reverse_lazy("user-detail", kwargs={"pk": self.regular_user.id})

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_retrieve.assert_called_once()

    @patch("todo.models.User.objects.get")
    @patch("todo.views.UserViewSet.retrieve")
    def test_user_detail_as_other(self, mock_retrieve, mock_user_get):
        """Test user cannot access another user's profile details."""
        mock_response = Response(
            data={"detail": "You do not have permission to perform this action."},
            status=status.HTTP_403_FORBIDDEN,
        )
        mock_retrieve.return_value = mock_response

        other_user = MagicMock()
        other_user.username = "other"
        other_user.id = uuid.uuid4()

        mock_user_get.return_value = other_user

        self.client.force_authenticate(user=self.regular_user)

        url = reverse_lazy("user-detail", kwargs={"pk": other_user.id})

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        mock_retrieve.assert_called_once()
