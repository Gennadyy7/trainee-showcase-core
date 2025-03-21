from unittest.mock import Mock, patch

from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import SAFE_METHODS

from todo.models import Permission, Project, ProjectUser
from todo.permissions import (
    GeneralPermission,
    IsSafeOrSuperUser,
    ProjectPermission,
    ProjectUserPermission,
    TaskPermission,
    UserPermission,
)


class GeneralPermissionTestCase(TestCase):
    def setUp(self):
        self.permission = GeneralPermission()

        self.user = Mock()
        self.project = Mock()
        self.obj = Mock()
        self.role = Mock()

    def test_get_action_from_request_with_valid_methods(self):
        """Test HTTP method to permission action mapping."""
        request = Mock()

        valid_methods = {
            "GET": Permission.READ,
            "HEAD": Permission.READ,
            "OPTIONS": Permission.READ,
            "POST": Permission.CREATE,
            "PUT": Permission.UPDATE,
            "PATCH": Permission.UPDATE,
            "DELETE": Permission.DELETE,
        }

        for method, expected_action in valid_methods.items():
            request.method = method
            result = self.permission._get_action_from_request(request)
            self.assertEqual(result, expected_action)

    def test_is_anonymous_user_with_authenticated_user(self):
        """Test returns False for authenticated users."""
        self.assertFalse(self.permission._is_anonymous_user(self.user))

    def test_is_anonymous_user_with_anonymous_user(self):
        """Test returns True for anonymous users."""
        anonymous_user = AnonymousUser()
        self.assertTrue(self.permission._is_anonymous_user(anonymous_user))

    @patch("todo.permissions.ProjectUser.objects.get")
    def test_get_role_for_user_in_project_with_existing_role(self, mock_get):
        """Test retrieves existing project role for user."""
        mock_get.return_value = Mock(role=self.role)

        result = self.permission._get_role_for_user_in_project(self.user, self.project)
        self.assertEqual(result, self.role)
        mock_get.assert_called_once_with(project=self.project, user=self.user)

    @patch("todo.permissions.ProjectUser.objects.get")
    def test_get_role_for_user_in_project_with_nonexistent_role(self, mock_get):
        """Test returns None when user has no project role."""
        mock_get.side_effect = ProjectUser.DoesNotExist

        result = self.permission._get_role_for_user_in_project(self.user, self.project)
        self.assertIsNone(result)
        mock_get.assert_called_once_with(project=self.project, user=self.user)

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    def test_check_obj_permissions_without_field_name(self, mock_get_role):
        """Test permission check without field specification."""
        mock_get_role.return_value = self.role
        self.role.permissions.filter.return_value.exists.return_value = True

        result = self.permission._check_obj_permissions(self.user, Permission.READ, self.obj)
        self.assertTrue(result)
        mock_get_role.assert_called_once_with(self.user, self.obj.project)
        self.role.permissions.filter.assert_called_once_with(
            action=Permission.READ, target_model=self.obj.__class__.__name__.lower()
        )

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    def test_check_obj_permissions_with_field_name(self, mock_get_role):
        """Test permission check with field specification."""
        mock_get_role.return_value = self.role
        self.role.permissions.filter.return_value.exists.return_value = True

        result = self.permission._check_obj_permissions(
            self.user, Permission.EDIT_FIELD, self.obj, "field_name"
        )
        self.assertTrue(result)
        mock_get_role.assert_called_once_with(self.user, self.obj.project)
        self.role.permissions.filter.assert_called_once_with(
            action=Permission.EDIT_FIELD,
            target_model=self.obj.__class__.__name__.lower(),
            field_name="field_name",
        )

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    def test_check_obj_permissions_with_invalid_action(self, mock_get_role):
        """Test returns False for invalid permission actions."""
        mock_get_role.return_value = self.role

        result = self.permission._check_obj_permissions(
            self.user, "INVALID_ACTION", self.obj, "field_name"
        )
        self.assertFalse(result)
        self.role.permissions.filter.assert_not_called()

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    def test_check_obj_permissions_with_no_role(self, mock_get_role):
        """Test returns False when user has no project role."""
        mock_get_role.return_value = None

        result = self.permission._check_obj_permissions(self.user, Permission.READ, self.obj)
        self.assertFalse(result)
        mock_get_role.assert_called_once_with(self.user, self.obj.project)


class ProjectPermissionTestCase(TestCase):
    def setUp(self):
        self.permission = ProjectPermission()

        self.request = Mock()
        self.view = Mock()
        self.obj = Mock()

        self.user = Mock()
        self.user.is_superuser = False
        self.user.is_authenticated = True
        self.request.user = self.user

    def test_has_permission_with_anonymous_user(self):
        """Test denies access for anonymous users."""
        self.request.user.is_authenticated = False
        result = self.permission.has_permission(self.request, self.view)
        self.assertFalse(result)

    def test_has_permission_with_invalid_action(self):
        """Test denies requests with invalid HTTP methods."""
        self.request.method = "INVALID_METHOD"
        with patch.object(GeneralPermission, "_get_action_from_request", return_value=None):
            result = self.permission.has_permission(self.request, self.view)
            self.assertFalse(result)

    def test_has_permission_with_valid_action(self):
        """Test allows valid actions for authenticated users."""
        self.request.method = "GET"
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.READ
        ):
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_with_read_action(self, mock_check_obj_permissions):
        """Test allows read access with proper permissions."""
        self.request.method = "GET"
        mock_check_obj_permissions.return_value = True
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.READ
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertTrue(result)
            mock_check_obj_permissions.assert_called_once_with(
                self.user, Permission.READ, self.obj
            )

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_with_update_action(self, mock_check_obj_permissions):
        """Test allows update when all fields are permitted."""
        self.request.method = "PUT"
        self.request.data = {"field1": "value1", "field2": "value2"}

        def side_effect(user, action, obj, field_name=None):  # pylint: disable=W0613
            return True

        mock_check_obj_permissions.side_effect = side_effect
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertTrue(result)
            self.assertEqual(mock_check_obj_permissions.call_count, len(self.request.data))

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_with_update_action_denied(self, mock_check_obj_permissions):
        """Test denies update when any field lacks permission."""
        self.request.method = "PUT"
        self.request.data = {"field1": "value1", "field2": "value2"}

        def side_effect(user, action, obj, field_name=None):  # pylint: disable=W0613
            if field_name == "field2":
                return False
            return True

        mock_check_obj_permissions.side_effect = side_effect

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertFalse(result)

    def test_has_permission_with_create_action(self):
        """Test allows create action for valid requests."""
        self.request.method = "POST"
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)

    def test_has_object_permission_superuser(self):
        """Test allows superuser access regardless of permissions."""
        self.user.is_superuser = True
        result = self.permission.has_permission(self.request, self.view)
        self.assertTrue(result)

    def test_has_object_permission_update_empty_data(self):
        """Test denies update with empty request data."""
        self.request.method = "PUT"
        self.request.data = {}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertFalse(result)

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_nullify_field(self, mock_check_obj_permissions):
        """Test handles nullify field permission checks."""
        self.request.method = "PATCH"
        self.request.data = {"field1": None}

        mock_check_obj_permissions.side_effect = lambda u, a, o, f=None: (
            a == Permission.NULLIFY_FIELD and f == "field1"
        )

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertTrue(result)
            mock_check_obj_permissions.assert_called_with(
                self.user, Permission.NULLIFY_FIELD, self.obj, "field1"
            )


class TaskPermissionTestCase(TestCase):
    def setUp(self):
        self.permission = TaskPermission()

        self.user = Mock()
        self.user.is_superuser = False
        self.user.is_authenticated = True
        self.project = Mock(spec=Project)
        self.task = Mock(project=self.project)
        self.role = Mock()

        self.request = Mock()
        self.view = Mock()
        self.obj = Mock()

        self.request.user = self.user

    def test_has_permission_anonymous_user(self):
        """Test denies access for anonymous users."""
        self.request.user.is_authenticated = False

        result = self.permission.has_permission(self.request, self.view)
        self.assertFalse(result)

    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_missing_project(self, mock_get):  # pylint: disable=W0613
        """Test validation error when project is missing in create request."""
        self.request.data = {}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            with self.assertRaises(ValidationError) as cm:
                self.permission.has_permission(self.request, self.view)
            self.assertIn("This field is required", str(cm.exception))

    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_invalid_project(self, mock_get):
        """Test denies create for non-existent projects."""
        mock_get.side_effect = Project.DoesNotExist

        self.request.data = {"project": 999}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            with self.assertRaises(ValidationError) as cm:
                self.permission.has_permission(self.request, self.view)
            self.assertIn("Project with this ID does not exist", str(cm.exception))

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_no_permission(self, mock_project_get, mock_get_role):
        """Test denies create without proper permissions."""
        mock_project_get.return_value = self.project
        mock_get_role.return_value = self.role
        self.role.permissions.filter.return_value.exists.return_value = False

        self.request.data = {"project": 1}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            result = self.permission.has_permission(self.request, self.view)
            self.assertFalse(result)

    def test_has_permission_with_none_action(self):
        """Test denies requests with undefined actions."""
        with patch.object(GeneralPermission, "_get_action_from_request", return_value=None):
            result = self.permission.has_permission(self.request, self.view)
            self.assertFalse(result)

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_success(self, mock_project_get, mock_get_role):
        """Test allows create with valid permissions."""
        mock_project_get.return_value = self.project
        mock_get_role.return_value = self.role
        self.role.permissions.filter.return_value.exists.return_value = True

        self.request.data = {"project": 1}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)

    def test_has_object_permission_superuser(self):
        """Test allows superuser access to object."""
        self.user.is_superuser = True
        result = self.permission.has_permission(self.request, self.view)
        self.assertTrue(result)

    def test_has_object_permission_update_empty_data(self):
        """Test denies update with empty data payload."""
        self.task.project = Mock(spec=Project)
        self.task.project.id = 1

        self.request.data = {}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.task)
            self.assertFalse(result)

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_update_success(self, mock_check_obj_permissions):
        """Test allows update with proper field permissions."""
        mock_check_obj_permissions.side_effect = lambda u, a, o, f=None: True
        self.request.data = {"title": "New", "description": None}

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertTrue(result)
            mock_check_obj_permissions.assert_any_call(
                self.user, Permission.EDIT_FIELD, self.obj, "title"
            )
            mock_check_obj_permissions.assert_any_call(
                self.user, Permission.NULLIFY_FIELD, self.obj, "description"
            )

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_update_partial_fail(self, mock_check_obj_permissions):
        """Test denies update when any field permission fails."""
        mock_check_obj_permissions.side_effect = [True, False]
        self.request.data = {"title": "New", "priority": None}

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertFalse(result)

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_non_update_action(self, mock_check_obj_permissions):
        """Test allows non-update actions with proper permissions."""
        mock_check_obj_permissions.return_value = True
        self.request.data = {}

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.READ
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertTrue(result)
            mock_check_obj_permissions.assert_called_once_with(
                self.user, Permission.READ, self.obj
            )


class IsSafeOrSuperUserTestCase(TestCase):
    def setUp(self):
        self.permission = IsSafeOrSuperUser()

        self.user = Mock()
        self.user.is_superuser = False
        self.user.is_authenticated = True

        self.superuser = Mock()
        self.superuser.is_superuser = True
        self.superuser.is_authenticated = True
        self.anonymous_user = AnonymousUser()

        self.request = Mock()
        self.view = Mock()

    def test_has_permission_anonymous_user(self):
        """Test denies access for anonymous users."""
        self.request.user = self.anonymous_user
        result = self.permission.has_permission(self.request, self.view)
        self.assertFalse(result)

    def test_has_permission_safe_method_authenticated_user(self):
        """Test allows safe methods for authenticated users."""
        self.request.user = self.user
        for method in SAFE_METHODS:
            self.request.method = method
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)

    def test_has_permission_unsafe_method_authenticated_user(self):
        """Test denies unsafe methods for non-superusers."""
        self.request.user = self.user
        unsafe_methods = ["POST", "PUT", "PATCH", "DELETE"]
        for method in unsafe_methods:
            self.request.method = method
            result = self.permission.has_permission(self.request, self.view)
            self.assertFalse(result)

    def test_has_permission_unsafe_method_superuser(self):
        """Test allows unsafe methods for superusers."""
        self.request.user = self.superuser
        unsafe_methods = ["POST", "PUT", "PATCH", "DELETE"]
        for method in unsafe_methods:
            self.request.method = method
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)


class ProjectUserPermissionTestCase(TestCase):
    def setUp(self):
        self.permission = ProjectUserPermission()

        self.user = Mock()
        self.user.is_superuser = False
        self.user.is_authenticated = True
        self.project = Mock(spec=Project)
        self.project_user = Mock(project=self.project)
        self.role = Mock()

        self.request = Mock()
        self.view = Mock()
        self.obj = Mock()

        self.request.user = self.user

    def test_has_permission_anonymous_user(self):
        """Test denies access for anonymous users."""
        self.request.user.is_authenticated = False

        result = self.permission.has_permission(self.request, self.view)
        self.assertFalse(result)

    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_missing_project(self, mock_get):  # pylint: disable=W0613
        """Test validation error when project is missing in create request."""
        self.request.data = {}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            with self.assertRaises(ValidationError) as cm:
                self.permission.has_permission(self.request, self.view)
            self.assertIn("This field is required", str(cm.exception))

    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_invalid_project(self, mock_get):
        """Test denies create for non-existent projects."""
        mock_get.side_effect = Project.DoesNotExist

        self.request.data = {"project": 999}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            with self.assertRaises(ValidationError) as cm:
                self.permission.has_permission(self.request, self.view)
            self.assertIn("Project with this ID does not exist", str(cm.exception))

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_no_permission(self, mock_project_get, mock_get_role):
        """Test denies create without proper permissions."""
        mock_project_get.return_value = self.project
        mock_get_role.return_value = self.role
        self.role.permissions.filter.return_value.exists.return_value = False

        self.request.data = {"project": 1}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            result = self.permission.has_permission(self.request, self.view)
            self.assertFalse(result)

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    @patch("todo.permissions.Project.objects.get")
    def test_has_permission_create_success(self, mock_project_get, mock_get_role):
        """Test allows create with valid permissions."""
        mock_project_get.return_value = self.project
        mock_get_role.return_value = self.role
        self.role.permissions.filter.return_value.exists.return_value = True

        self.request.data = {"project": 1}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.CREATE
        ):
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)

    def test_has_object_permission_superuser(self):
        """Test allows superuser access to object."""
        self.user.is_superuser = True
        result = self.permission.has_permission(self.request, self.view)
        self.assertTrue(result)

    def test_has_object_permission_update_empty_data(self):
        """Test denies update with empty data payload."""
        self.request.data = {}
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertFalse(result)

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_update_success(self, mock_check_obj_permissions):
        """Test allows update with proper field permissions."""
        mock_check_obj_permissions.side_effect = lambda u, a, o, f=None: True
        self.request.data = {"role": "new_role", "status": None}

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertTrue(result)
            mock_check_obj_permissions.assert_any_call(
                self.user, Permission.EDIT_FIELD, self.obj, "role"
            )
            mock_check_obj_permissions.assert_any_call(
                self.user, Permission.NULLIFY_FIELD, self.obj, "status"
            )

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_update_partial_fail(self, mock_check_obj_permissions):
        """Test denies update when any field permission fails."""
        mock_check_obj_permissions.side_effect = [
            True,
            False,
        ]
        self.request.data = {"role": "new_role", "status": None}

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.UPDATE
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertFalse(result)

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_non_update_action(self, mock_check_obj_permissions):
        """Test allows non-update actions with proper permissions."""
        mock_check_obj_permissions.return_value = True
        self.request.data = {}

        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.READ
        ):
            result = self.permission.has_object_permission(self.request, self.view, self.obj)
            self.assertTrue(result)
            mock_check_obj_permissions.assert_called_once_with(
                self.user, Permission.READ, self.obj
            )


class UserPermissionTestCase(TestCase):
    def setUp(self):
        self.permission = UserPermission()

        self.user = Mock()
        self.user.is_superuser = False
        self.user.is_authenticated = True

        self.superuser = Mock()
        self.superuser.is_superuser = True
        self.superuser.is_authenticated = True

        self.request = Mock()
        self.view = Mock()

    def test_has_object_permission_superuser_safe_method(self):
        """Test allows superuser access to safe methods."""
        self.request.user = self.superuser
        for method in SAFE_METHODS:
            self.request.method = method
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)

    def test_has_object_permission_superuser_unsafe_method(self):
        """Test denies superuser access to unsafe methods."""
        self.request.user = self.superuser
        unsafe_methods = ["POST", "PUT", "PATCH", "DELETE"]
        for method in unsafe_methods:
            self.request.method = method
            result = self.permission.has_object_permission(self.request, self.view, self.user)
            self.assertFalse(result)

    def test_has_object_permission_user_own_object(self):
        """Test allows users to access their own object."""
        self.request.user = self.user
        result = self.permission.has_object_permission(self.request, self.view, self.user)
        self.assertTrue(result)

    def test_has_object_permission_user_other_object(self):
        """Test denies access to other users' objects."""
        other_user = Mock()
        other_user.is_superuser = False
        other_user.is_authenticated = True
        self.request.user = self.user
        result = self.permission.has_object_permission(self.request, self.view, other_user)
        self.assertFalse(result)
