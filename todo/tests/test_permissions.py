from unittest.mock import Mock, patch

from django.contrib.auth.models import AnonymousUser
from django.test import TestCase

from todo.models import Permission, ProjectUser
from todo.permissions import GeneralPermission, ProjectPermission


class GeneralPermissionTestCase(TestCase):
    def setUp(self):
        self.permission = GeneralPermission()

        self.user = Mock()
        self.project = Mock()
        self.obj = Mock()
        self.role = Mock()

    def test_get_action_from_request_with_valid_methods(self):
        """
        ...
        """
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
        """
        ...
        """
        self.assertFalse(self.permission._is_anonymous_user(self.user))

    def test_is_anonymous_user_with_anonymous_user(self):
        """
        ...
        """
        anonymous_user = AnonymousUser()
        self.assertTrue(self.permission._is_anonymous_user(anonymous_user))

    @patch("todo.permissions.ProjectUser.objects.get")
    def test_get_role_for_user_in_project_with_existing_role(self, mock_get):
        """
        ...
        """
        mock_get.return_value = Mock(role=self.role)

        result = self.permission._get_role_for_user_in_project(self.user, self.project)
        self.assertEqual(result, self.role)
        mock_get.assert_called_once_with(project=self.project, user=self.user)

    @patch("todo.permissions.ProjectUser.objects.get")
    def test_get_role_for_user_in_project_with_nonexistent_role(self, mock_get):
        """
        ...
        """
        mock_get.side_effect = ProjectUser.DoesNotExist

        result = self.permission._get_role_for_user_in_project(self.user, self.project)
        self.assertIsNone(result)
        mock_get.assert_called_once_with(project=self.project, user=self.user)

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    def test_check_obj_permissions_without_field_name(self, mock_get_role):
        """
        ...
        """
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
        """
        ...
        """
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
        """
        ...
        """
        mock_get_role.return_value = self.role

        result = self.permission._check_obj_permissions(
            self.user, "INVALID_ACTION", self.obj, "field_name"
        )
        self.assertFalse(result)
        self.role.permissions.filter.assert_not_called()

    @patch("todo.permissions.GeneralPermission._get_role_for_user_in_project")
    def test_check_obj_permissions_with_no_role(self, mock_get_role):
        """
        ...
        """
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
        """
        ...
        """
        self.request.user = Mock(is_authenticated=False)

        result = self.permission.has_permission(self.request, self.view)
        self.assertFalse(result)

    def test_has_permission_with_invalid_action(self):
        """
        ...
        """
        self.request.method = "INVALID_METHOD"
        with patch.object(GeneralPermission, "_get_action_from_request", return_value=None):
            result = self.permission.has_permission(self.request, self.view)
            self.assertFalse(result)

    def test_has_permission_with_valid_action(self):
        """
        ...
        """
        self.request.method = "GET"
        with patch.object(
            GeneralPermission, "_get_action_from_request", return_value=Permission.READ
        ):
            result = self.permission.has_permission(self.request, self.view)
            self.assertTrue(result)

    @patch("todo.permissions.GeneralPermission._check_obj_permissions")
    def test_has_object_permission_with_read_action(self, mock_check_obj_permissions):
        """
        ...
        """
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
        """
        ...
        """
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
        """
        ...
        """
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
