from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import BasePermission

from todo.models import Permission, ProjectUser


class ProjectPermission(BasePermission):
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
