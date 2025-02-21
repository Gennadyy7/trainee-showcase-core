from rest_framework import filters, viewsets

from todo.filters import TaskStatusFilterBackend, TaskTitleFilterBackend
from todo.models import Permission, Project, Task
from todo.pagination import StandardPagination
from todo.permissions import ProjectPermission
from todo.serializers import ProjectSerializer, TaskSerializer


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    pagination_class = StandardPagination
    permission_classes = [ProjectPermission]

    def get_queryset(self):
        """
        Returns a queryset of projects based on the user's permissions.

        - Superusers can view all projects.
        - Regular users can only view projects where they have the 'READ' permission.
        """
        user = self.request.user
        if user.is_superuser:
            return Project.objects.all()
        return Project.objects.filter(
            projectuser__user=user, projectuser__role__permissions__action=Permission.READ
        ).distinct()


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    pagination_class = StandardPagination
    filter_backends = [TaskTitleFilterBackend, TaskStatusFilterBackend, filters.OrderingFilter]
    ordering_fields = ["created_at", "title"]
