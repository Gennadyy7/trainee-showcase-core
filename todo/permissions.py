from django.contrib.auth.models import AnonymousUser
from rest_framework import permissions
from rest_framework.permissions import BasePermission

from todo.models import Permission, Project, ProjectUser


class GeneralPermission(BasePermission):
    @staticmethod
    def _get_action_from_request(request):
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


class ProjectPermission(GeneralPermission):
    @staticmethod
    def _check_permission(user, action, project, field_name=None):
        if field_name and action not in Permission.FIELD_ACTIONS:
            return False
        try:
            project_user = ProjectUser.objects.get(project=project, user=user)
            role = project_user.role

            if field_name:
                return role.permissions.filter(
                    action=action, target_model="project", field_name=field_name
                ).exists()
            return role.permissions.filter(action=action, target_model="project").exists()
        except ProjectUser.DoesNotExist:
            return False

    def has_permission(self, request, view):  # pylint: disable=W0613
        """
        Determines if the user has permission to perform the requested action on the target model.
        """
        user = request.user
        if isinstance(user, AnonymousUser):
            return False

        action = self._get_action_from_request(request)
        if not action:
            return False

        return True

    def has_object_permission(self, request, view, obj):  # pylint: disable=W0613
        """
        Determines if the user has permission to perform the requested action on a specific object.
        """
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
                    return self._check_permission(user, Permission.NULLIFY_FIELD, obj, field_name)
                return self._check_permission(user, Permission.EDIT_FIELD, obj, field_name)

            return all(check_field_permission(field_name) for field_name in updated_fields)

        return self._check_permission(user, action, obj)


class TaskPermission(GeneralPermission):
    @staticmethod
    def _check_task_from_project_permission(user, action, project):
        try:
            project_user = ProjectUser.objects.get(project=project, user=user)
            role = project_user.role
            return role.permissions.filter(action=action, target_model="task").exists()
        except ProjectUser.DoesNotExist:
            return False

    @staticmethod
    def _check_permission(user, action, task, field_name=None):
        if (field_name and action not in Permission.FIELD_ACTIONS) or (not task.project):
            return False
        try:
            project_user = ProjectUser.objects.get(project=task.project, user=user)
            role = project_user.role
            if field_name:
                return role.permissions.filter(
                    action=action, target_model="task", field_name=field_name
                ).exists()
            return role.permissions.filter(action=action, target_model="task").exists()
        except ProjectUser.DoesNotExist:
            return False

    def has_permission(self, request, view):  # pylint: disable=W0613
        """
        Checks if the user has permission to perform the requested action.

        For CREATE actions, verifies that:
        1. The user is authenticated.
        2. A valid 'project' ID is provided in the request data.
        3. The user has the CREATE permission for the specified project.

        Returns:
            bool: True if the user has permission, False otherwise.
        """
        user = request.user
        if isinstance(user, AnonymousUser):
            return False
        action = self._get_action_from_request(request)
        if not action:
            return False
        if action == Permission.CREATE:
            project_id = request.data.get("project") if request.data else None
            if not project_id:
                return False
            try:
                project = Project.objects.get(id=project_id)
                return self._check_task_from_project_permission(user, Permission.CREATE, project)
            except Project.DoesNotExist:
                return False
        return True

    def has_object_permission(self, request, view, obj):  # pylint: disable=W0613
        """
        Checks if the user has permission to perform
        the requested action on a specific object.

        Logic:
        1. Superusers always have permission.
        2. For UPDATE actions:
           - Ensures the request contains data.
           - Verifies that the user has permission to edit or
           nullify each field in the request data.
        3. For other actions:
           - Checks if the user has the required permission for
           the specified action on the object.

        Parameters:
            request (Request): The incoming request object.
            view (View): The view being accessed.
            obj (object): The object being checked for permissions.

        Returns:
            bool: True if the user has permission, False otherwise.
        """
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
                    return self._check_permission(user, Permission.NULLIFY_FIELD, obj, field_name)
                return self._check_permission(user, Permission.EDIT_FIELD, obj, field_name)

            return all(check_field_permission(field_name) for field_name in updated_fields)
        return self._check_permission(user, action, obj)


class IsSafeOrSuperUser(BasePermission):
    def has_permission(self, request, view):  # pylint: disable=W0613
        """
        Determines if the user has permission to access the view.

        Logic:
        1. Denied for anonymous users.
        2. Allowed for safe methods (e.g., GET, HEAD, OPTIONS).
        3. Otherwise, only superusers have access.

        Parameters:
            request (Request): The incoming request object.
            view (View): The view being accessed.

        Returns:
            bool: True if the user has permission, False otherwise.
        """
        user = request.user
        if isinstance(user, AnonymousUser):
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and user.is_superuser)
