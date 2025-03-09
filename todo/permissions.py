from django.contrib.auth.models import AnonymousUser
from rest_framework import permissions
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission

from todo.models import Permission, Project, ProjectUser


class GeneralPermission(BasePermission):
    SAFE_METHODS = permissions.SAFE_METHODS

    @staticmethod
    def _get_action_from_request(request):
        """Map HTTP request method to corresponding permission action type."""
        method = request.method.lower()
        mapping = {
            "get": Permission.READ,
            "head": Permission.READ,
            "options": Permission.READ,
            "post": Permission.CREATE,
            "put": Permission.UPDATE,
            "patch": Permission.UPDATE,
            "delete": Permission.DELETE,
        }
        return mapping.get(method)

    @staticmethod
    def _is_anonymous_user(user):
        """Check if user is anonymous (not authenticated)."""
        return isinstance(user, AnonymousUser)

    @staticmethod
    def _check_obj_permissions(user, action, obj, field_name=None):
        """
        Verify user permissions for specific object actions.

        Checks:
        - Field-specific permissions for EDIT_FIELD/NULLIFY_FIELD actions
        - Role existence in project context
        - Permission existence in role's permission set
        """
        if field_name and action not in Permission.FIELD_ACTIONS:
            return False
        try:
            role = GeneralPermission._get_role_for_user_in_project(
                user, obj if isinstance(obj, Project) else obj.project
            )
            if not role:
                return False

            if field_name:
                return role.permissions.filter(
                    action=action,
                    target_model=obj.__class__.__name__.lower(),
                    field_name=field_name,
                ).exists()
            return role.permissions.filter(
                action=action, target_model=obj.__class__.__name__.lower()
            ).exists()
        except ProjectUser.DoesNotExist:
            return False

    @staticmethod
    def _get_role_for_user_in_project(user, project):
        """Retrieve user's role in given project or return None if not found."""
        try:
            project_user = ProjectUser.objects.get(project=project, user=user)
            return project_user.role
        except ProjectUser.DoesNotExist:
            return None


class ProjectPermission(GeneralPermission):
    def has_permission(self, request, view):  # pylint: disable=W0613
        """Check global permissions for project-related actions."""
        user = request.user
        if not user.is_authenticated:
            return False

        action = self._get_action_from_request(request)
        if not action:
            return False

        return True

    def has_object_permission(self, request, view, obj):  # pylint: disable=W0613
        """Check object-level permissions for project instances."""
        user = request.user
        if user.is_superuser:
            return True
        action = self._get_action_from_request(request)

        if action == Permission.UPDATE:
            if not request.data:
                return False
            updated_fields = request.data.keys()

            def check_field_permission(field_name):
                value = request.data.get(field_name)
                if value is None:
                    return self._check_obj_permissions(
                        user, Permission.NULLIFY_FIELD, obj, field_name
                    )
                return self._check_obj_permissions(user, Permission.EDIT_FIELD, obj, field_name)

            return all(check_field_permission(field_name) for field_name in updated_fields)

        return self._check_obj_permissions(user, action, obj)


class TaskPermission(GeneralPermission):
    def has_permission(self, request, view):  # pylint: disable=W0613
        """Check global permissions for task-related actions."""
        user = request.user
        if not user.is_authenticated:
            return False
        action = self._get_action_from_request(request)
        if not action:
            return False
        if action == Permission.CREATE:
            project_id = request.data.get("project") if request.data else None
            if not project_id:
                raise ValidationError({"project": ["This field is required."]})
            try:
                project = Project.objects.get(id=project_id)
                role = self._get_role_for_user_in_project(user, project)
                return (
                    role
                    and role.permissions.filter(
                        action=Permission.CREATE, target_model="task"
                    ).exists()
                )
            except Project.DoesNotExist:
                return False
        return True

    def has_object_permission(self, request, view, obj):  # pylint: disable=W0613
        """Check object-level permissions for task instances."""
        user = request.user
        if user.is_superuser:
            return True
        action = self._get_action_from_request(request)
        if action == Permission.UPDATE:
            if not request.data:
                return False
            updated_fields = request.data.keys()

            def check_field_permission(field_name):
                value = request.data.get(field_name)
                if value is None:
                    return self._check_obj_permissions(
                        user, Permission.NULLIFY_FIELD, obj, field_name
                    )
                return self._check_obj_permissions(user, Permission.EDIT_FIELD, obj, field_name)

            return all(check_field_permission(field_name) for field_name in updated_fields)
        return self._check_obj_permissions(user, action, obj)


class IsSafeOrSuperUser(BasePermission):
    def has_permission(self, request, view):  # pylint: disable=W0613
        """Check if request is safe or made by superuser."""
        user = request.user
        if isinstance(user, AnonymousUser):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and user.is_superuser)


class ProjectUserPermission(GeneralPermission):
    def has_permission(self, request, view):  # pylint: disable=W0613
        """Check global permissions for project user management actions."""
        user = request.user
        if isinstance(user, AnonymousUser):
            return False
        action = self._get_action_from_request(request)
        if not action:
            return False
        if action == Permission.CREATE:
            project_id = request.data.get("project") if request.data else None
            if not project_id:
                raise ValidationError({"project": ["This field is required."]})
            try:
                project = Project.objects.get(id=project_id)
                role = self._get_role_for_user_in_project(user, project)
                return (
                    role
                    and role.permissions.filter(
                        action=Permission.CREATE, target_model="projectuser"
                    ).exists()
                )
            except Project.DoesNotExist:
                return False
        return True

    def has_object_permission(self, request, view, obj):  # pylint: disable=W0613
        """Check object-level permissions for project user instances."""
        user = request.user
        if user.is_superuser:
            return True
        action = self._get_action_from_request(request)
        if action == Permission.UPDATE:
            if not request.data:
                return False
            updated_fields = request.data.keys()

            def check_field_permission(field_name):
                value = request.data.get(field_name)
                if value is None:
                    return self._check_obj_permissions(
                        user, Permission.NULLIFY_FIELD, obj, field_name
                    )
                return self._check_obj_permissions(user, Permission.EDIT_FIELD, obj, field_name)

            return all(check_field_permission(field_name) for field_name in updated_fields)
        return self._check_obj_permissions(user, action, obj)


class UserPermission(BasePermission):
    def has_object_permission(self, request, view, obj):  # pylint: disable=W0613
        """Check if user can access the requested user object."""
        user = request.user
        if user.is_superuser and request.method in permissions.SAFE_METHODS:
            return True
        return obj == user
