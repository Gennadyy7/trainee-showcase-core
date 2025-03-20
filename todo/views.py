from django.contrib.auth import get_user_model
from django.db.models import Q
from django.db.transaction import atomic
from django.utils import timezone
from rest_framework import filters, mixins, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from todo.filters import TaskStatusFilterBackend, TaskTitleFilterBackend
from todo.models import (
    Invitation,
    Notification,
    Permission,
    Project,
    ProjectUser,
    Role,
    Task,
)
from todo.pagination import StandardPagination
from todo.permissions import (
    InvitationPermission,
    IsInvitedUser,
    IsSafeOrSuperUser,
    ProjectPermission,
    ProjectUserPermission,
    TaskPermission,
    UserPermission,
)
from todo.serializers import (
    InvitationSerializer,
    PermissionSerializer,
    ProjectSerializer,
    ProjectUserSerializer,
    RoleSerializer,
    TaskSerializer,
    UserSerializer,
)


class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.all()
    serializer_class = ProjectSerializer
    pagination_class = StandardPagination
    permission_classes = [ProjectPermission]

    def get_queryset(self):
        """Return queryset filtered by user's project access permissions."""
        user = self.request.user
        if user.is_superuser:
            return Project.objects.all()
        return Project.objects.filter(
            projectuser__user=user, projectuser__role__permissions__action=Permission.READ
        ).distinct()

    @atomic
    def perform_create(self, serializer):
        """Create project and assign admin role to creator."""
        project = serializer.save()
        creator = self.request.user
        admin_role, created = Role.objects.get_or_create(name="admin")
        if created:
            all_permissions = Permission.objects.all()
            admin_role.permissions.set(all_permissions)

        ProjectUser.objects.create(
            project=project,
            user=creator,
            role=admin_role,
            created_by=creator,
        )


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    pagination_class = StandardPagination
    filter_backends = [TaskTitleFilterBackend, TaskStatusFilterBackend, filters.OrderingFilter]
    ordering_fields = ["created_at", "title"]
    permission_classes = [TaskPermission]

    def get_queryset(self):
        """Return tasks from projects user has access to."""
        user = self.request.user
        if user.is_superuser:
            return Task.objects.all()
        user_projects = Project.objects.filter(
            projectuser__user=user,
            projectuser__role__permissions__action=Permission.READ,
        ).distinct()
        return Task.objects.filter(project__in=user_projects).distinct()

    def perform_create(self, serializer):
        """Automatically set current user as task creator."""
        serializer.save(created_by=self.request.user)


class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsSafeOrSuperUser]


class PermissionViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, GenericViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [IsAuthenticated]


class ProjectUserViewSet(viewsets.ModelViewSet):
    queryset = ProjectUser.objects.all()
    serializer_class = ProjectUserSerializer
    permission_classes = [ProjectUserPermission]


class UserViewSet(viewsets.ModelViewSet):
    queryset = get_user_model().objects.all()
    serializer_class = UserSerializer
    permission_classes = [UserPermission]

    # Delete it when you don't need it
    def get_queryset(self):
        """..."""
        qs = super().get_queryset()
        print(Notification.objects.all())
        users = get_user_model().objects.all()
        for user in users:
            token, _ = Token.objects.get_or_create(user=user)
            print(f"User {user.username} token: {token.key}")
        return qs

    # Delete it when you don't need it
    def create(self, request, *args, **kwargs):
        """
        ...
        """
        response = super().create(request, *args, **kwargs)
        user_id = response.data.get("id")
        user = get_user_model().objects.filter(id=user_id).first()
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            print(f"User {user.username} token: {token.key}")
        return response


class InvitationViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    GenericViewSet,
):
    queryset = Invitation.objects.all()
    serializer_class = InvitationSerializer
    permission_classes = [InvitationPermission]

    def get_queryset(self):
        """
        Outputs either all superuser invitation objects or
        only those corresponding to a regular user.
        """
        user = self.request.user
        if user.is_superuser:
            return Invitation.objects.all()
        return Invitation.objects.filter(Q(invited_by=user) | Q(invited_user=user))

    @action(detail=True, methods=["post"], permission_classes=[IsInvitedUser])
    def accept(self, request):  # pylint: disable=W0613
        """
        Accepts the invitation if it is valid and not expired.
        """
        invitation = self.get_object()

        if invitation.expires_at < timezone.now():
            return Response({"error": "Invitation expired"}, status=status.HTTP_400_BAD_REQUEST)

        if invitation.accepted:
            return Response({"error": "Already accepted"}, status=status.HTTP_400_BAD_REQUEST)

        invitation.accepted = True
        invitation.save()

        ProjectUser.objects.create(
            user=invitation.invited_user, project=invitation.project, role=invitation.role
        )

        return Response({"status": "Invitation accepted"}, status=status.HTTP_200_OK)
