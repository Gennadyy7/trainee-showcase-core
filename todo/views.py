from django.db.transaction import atomic
from rest_framework import filters, viewsets

from todo.filters import TaskStatusFilterBackend, TaskTitleFilterBackend
from todo.models import Permission, Project, ProjectUser, Role, Task
from todo.pagination import StandardPagination
from todo.permissions import ProjectPermission
from todo.serializers import ProjectSerializer, TaskSerializer


class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.all()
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

    @atomic
    def perform_create(self, serializer):
        """
        Creates a new project and automatically adds the project creator as an administrator.

        When creating a new project:
        1. Saves the project using the serializer.
        2. Retrieves or creates the "admin" role and
        assigns all available permissions to it (if the role is newly created).
        3. Creates a record in the ProjectUser table
        linking the project creator to the new project,
           marking them as the creator (`is_creator=True`) and assigning the admin role.

        Parameters:
        serializer (Serializer): The serializer containing data for project creation.

        Returns:
        None
        """
        project = serializer.save()
        creator = self.request.user
        admin_role, created = Role.objects.get_or_create(name="admin")
        if created:
            all_permissions = Permission.objects.all()
            admin_role.permissions.set(all_permissions)

        ProjectUser.objects.create(
            project=project,
            user=creator,
            is_creator=True,
            role=admin_role,
        )


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    pagination_class = StandardPagination
    filter_backends = [TaskTitleFilterBackend, TaskStatusFilterBackend, filters.OrderingFilter]
    ordering_fields = ["created_at", "title"]
