from django.contrib.auth.models import AnonymousUser
from rest_framework.permissions import BasePermission

from todo.models import Permission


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
    def _check_permission(_user, action, _target_model, field_name=None):
        if field_name and action not in Permission.FIELD_ACTIONS:
            return False
        return True

    def has_permission(self, request, view):
        """
        Determines if the user has permission to perform the requested action on the target model.
        """
        user = request.user
        if isinstance(user, AnonymousUser):
            return False

        action = self._get_action_from_request(request)
        if not action:
            return False

        target_model = view.queryset.model._meta.model_name
        print(f"Model name: {target_model}")

        return self._check_permission(user, action, target_model)
