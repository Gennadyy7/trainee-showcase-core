from unittest.mock import MagicMock, patch

import pytest

from todo.models import Permission, Role
from todo.serializers import ProjectSerializer, ProjectUserSerializer, RoleSerializer


class TestProjectSerializer:
    @pytest.mark.parametrize(
        "input_data, expected_output",
        [
            (
                {"name": "Test Project"},
                {
                    "id": "mocked-uuid",
                    "name": "Test Project",
                    "description": None,
                    "logo_url": None,
                    "created_at": "mocked-datetime",
                    "updated_at": "mocked-datetime",
                    "users": [],
                },
            ),
            (
                {
                    "name": "Full Project",
                    "description": "This is a full project",
                    "logo_url": "http://example.com/logo.png",
                },
                {
                    "id": "mocked-uuid",
                    "name": "Full Project",
                    "description": "This is a full project",
                    "logo_url": "http://example.com/logo.png",
                    "created_at": "mocked-datetime",
                    "updated_at": "mocked-datetime",
                    "users": [],
                },
            ),
        ],
    )
    def test_serialization(self, input_data, expected_output):
        """Test project serialization with minimal and full input data scenarios."""
        mock_project = MagicMock()
        mock_project.id = "mocked-uuid"
        mock_project.name = input_data.get("name")
        mock_project.description = input_data.get("description")
        mock_project.logo_url = input_data.get("logo_url")
        mock_project.created_at.astimezone.return_value.isoformat.return_value = "mocked-datetime"
        mock_project.updated_at.astimezone.return_value.isoformat.return_value = "mocked-datetime"
        mock_project.users.all.return_value = []
        serializer = ProjectSerializer(instance=mock_project)
        assert serializer.data == expected_output


class TestRoleSerializer:
    @pytest.mark.parametrize(
        "input_data, expected_output",
        [
            (
                {"name": "Editor", "permissions": []},
                {"id": "mocked-uuid", "name": "Editor", "permissions": []},
            ),
            (
                {
                    "name": "Admin",
                    "permissions": ["mock-permission-id-1", "mock-permission-id-2"],
                },
                {
                    "id": "mocked-uuid",
                    "name": "Admin",
                    "permissions": ["mock-permission-id-1", "mock-permission-id-2"],
                },
            ),
        ],
    )
    def test_serialization(self, input_data, expected_output):
        """Test role serialization including permission handling for different configurations."""
        mock_role = MagicMock(spec=Role)
        mock_role.id = "mocked-uuid"
        mock_role.name = input_data.get("name")

        mock_permissions = [
            MagicMock(spec=Permission, pk=perm_id) for perm_id in input_data.get("permissions", [])
        ]

        mock_role.permissions.all.return_value = mock_permissions

        serializer = RoleSerializer(instance=mock_role)
        assert serializer.data == expected_output

    @patch("todo.models.Role.objects.create")
    @patch("todo.serializers.RoleSerializer.run_validation")
    def test_create_method(self, mock_validate, mock_create):
        """Test role creation through serializer with valid data and permission assignment."""
        mock_role = MagicMock(spec=Role)
        mock_role.id = "mocked-uuid"
        mock_role.name = "New Role"
        mock_role.permissions.set.return_value = None
        mock_create.return_value = mock_role

        data = {
            "name": "New Role",
            "permissions": ["mock-permission-uuid-1", "mock-permission-uuid-2"],
        }
        mock_validate.return_value = data

        print("Перед инициализацией сериалайзера")

        serializer = RoleSerializer(data=data)

        print("Перед валидацией")

        assert serializer.is_valid()

        print("Перед сохранением")

        role = serializer.save()

        print("Перед проверками")

        mock_create.assert_called_once_with(name="New Role")
        role.permissions.set.assert_called_once_with(
            ["mock-permission-uuid-1", "mock-permission-uuid-2"]
        )

        assert role.id == "mocked-uuid"
        assert role.name == "New Role"

    @patch("todo.models.Permission.objects.filter")
    @patch("todo.serializers.RoleSerializer.run_validation")
    def test_update_method(self, mock_validate, mock_filter):
        """Test role update process including permission reassignment and save behavior."""
        mock_role = MagicMock(spec=Role)
        mock_role.id = "mocked-uuid"
        mock_role.name = "Old Role"
        mock_role.permissions.set.return_value = None
        mock_role.save.return_value = None
        mock_permission1 = MagicMock(spec=Permission)
        mock_permission2 = MagicMock(spec=Permission)
        mock_permission1.id = "mock-permission-uuid-3"
        mock_permission2.id = "mock-permission-uuid-4"
        mock_filter.return_value = [mock_permission1, mock_permission2]

        data = {
            "name": "Updated Role",
            "permissions": ["mock-permission-uuid-3", "mock-permission-uuid-4"],
        }

        mock_validate.return_value = data

        serializer = RoleSerializer(instance=mock_role, data=data, partial=True)
        assert serializer.is_valid()
        updated_role = serializer.save()

        assert updated_role.name == "Updated Role"
        mock_role.permissions.set.assert_called_once_with([mock_permission1, mock_permission2])


class TestProjectUserSerializer:
    @patch("todo.models.ProjectUser.objects.create")
    @patch("todo.serializers.ProjectUserSerializer.run_validation")
    def test_create_method(self, mock_validate, mock_create):
        """Test ProjectUser creation via serializer with default values and validation flow."""
        mock_project_user = MagicMock()
        mock_project_user.id = "mocked-uuid"
        mock_project_user.user = "mocked-user"
        mock_project_user.role = "mocked-role"
        mock_project_user.project = "mocked-project"
        mock_project_user.is_creator = False
        mock_project_user.joined_at = "mocked-datetime"
        mock_create.return_value = mock_project_user

        data = {
            "user": "mocked-user",
            "role": "mocked-role",
            "project": "mocked-project",
        }

        mock_validate.return_value = data

        serializer = ProjectUserSerializer(data=data)

        assert serializer.is_valid()

        project_user = serializer.save()

        expected_create_data = {
            "user": "mocked-user",
            "role": "mocked-role",
            "project": "mocked-project",
            "is_creator": False,
        }
        mock_create.assert_called_once_with(**expected_create_data)

        assert project_user.id == "mocked-uuid"
        assert project_user.user == "mocked-user"
        assert project_user.role == "mocked-role"
        assert project_user.project == "mocked-project"
        assert project_user.is_creator is False
