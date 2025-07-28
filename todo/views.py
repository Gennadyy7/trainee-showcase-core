from typing import List, Type

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet

from core.kafka_utils import KafkaManager
from todo.filters import TaskFilterBackend
from todo.kafka_helper import get_kafka_result
from todo.message_handlers import MessageHandler
from todo.models import (
    Attachment,
    Invitation,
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
    IsSafeOrCreatorWithProjectOrSuperUser,
    ProjectPermission,
    ProjectUserPermission,
    TaskAttachmentPermission,
    TaskPermission,
    UserPermission,
)
from todo.serializers import (
    AuthorizationSerializer,
    InvitationAcceptSerializer,
    InvitationSerializer,
    PermissionSerializer,
    ProjectSerializer,
    ProjectUserSerializer,
    RefreshSerializer,
    ResendVerificationSerializer,
    ResetConfirmSerializer,
    ResetSerializer,
    RoleSerializer,
    TaskSerializer,
    UserRegistrationSerializer,
    UserSerializer,
    UsersQueryParamsSerializer,
    UserUpdateSerializer,
)


@extend_schema(tags=["CRUD For Project Entity/Setting And Removing Project Logo"])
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

    def perform_create(self, serializer):
        """Create project and assign admin role to creator."""
        creator = self.request.user
        project = serializer.save(created_by=creator)

        admin_role, created = Role.objects.get_or_create(name="admin")
        if created:
            all_permissions = Permission.objects.all()
            admin_role.permissions.set(all_permissions)

        ProjectUser.objects.create(
            project=project,
            user=creator,
            role=admin_role,
        )

    @action(
        detail=True,
        methods=["post"],
        url_path="logo/upload",
    )
    def upload_logo(self, request, *args, **kwargs):
        """
        Upload logo for the project.
        Generates pre-signed URL for direct upload to S3.
        """
        project = self.get_object()
        content_type = request.data.get("content_type")

        if project.logo_url:
            return Response(
                {"detail": "Project already has a logo. Delete it first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        message = {
            "event_type": "UPLOAD_URL_REQUEST",
            "file_type": "project_logo",
            "associated_id": str(project.id),
            "content_type": content_type,
        }

        kafka_manager = KafkaManager()
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_FILE_TOPIC, message)

        kafka_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_FILE_TO_CORE_TOPIC],
            group_id="file_group",
            message_handler=MessageHandler.handle_generate_upload_url_result,
            expected_request_id=request_id,
        )

        s3_key = kafka_data["s3_key"]
        public_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"
        project.logo_url = public_url
        project.save()

        return Response(
            {
                "upload_url": kafka_data["upload_url"],
                "expires_at": kafka_data["expires_at"],
            }
        )

    @action(
        detail=True,
        methods=["delete"],
        url_path="logo/delete",
        permission_classes=[ProjectPermission],
    )
    def delete_logo(self, request, *args, **kwargs):
        """
        Delete logo for the project.
        """
        project = self.get_object()

        if not project.logo_url:
            return Response(
                {"detail": "No logo found for this project."}, status=status.HTTP_404_NOT_FOUND
            )

        s3_key = project.logo_url.split("/")[-1]

        message = {
            "event_type": "DELETE_FILE_REQUEST",
            "file_type": "project_logo",
            "associated_id": str(project.id),
            "s3_key": s3_key,
        }

        kafka_manager = KafkaManager()
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_FILE_TOPIC, message)

        kafka_manager.consume_messages(
            topics=[settings.KAFKA_FILE_TO_CORE_TOPIC],
            group_id="file_group",
            message_handler=MessageHandler.handle_delete_file_result,
            expected_request_id=request_id,
        )

        project.logo_url = None
        project.save()

        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["CRUD For Task Entity/Setting And Removing Task Attachment"])
class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    pagination_class = StandardPagination
    filter_backends = [TaskFilterBackend, filters.OrderingFilter]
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

    @action(
        detail=True,
        methods=["post"],
        url_path="attachment/upload",
        permission_classes=[TaskAttachmentPermission],
    )
    def upload_attachment(self, request, *args, **kwargs):
        """
        Upload attachment for the task.
        Generates pre-signed URL for direct upload to S3.
        """
        task = self.get_object()
        content_type = request.data.get("content_type")

        if hasattr(task, "attachment"):
            return Response(
                {"detail": "Task already has an attachment. Delete it first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        message = {
            "event_type": "UPLOAD_URL_REQUEST",
            "file_type": "task_attachment",
            "associated_id": str(task.id),
            "content_type": content_type,
        }

        kafka_manager = KafkaManager()
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_FILE_TOPIC, message)

        kafka_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_FILE_TO_CORE_TOPIC],
            group_id="file_group",
            message_handler=MessageHandler.handle_generate_upload_url_result,
            expected_request_id=request_id,
        )

        s3_key = kafka_data["s3_key"]
        public_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"
        Attachment.objects.create(task=task, file_url=public_url)

        return Response(
            {
                "upload_url": kafka_data["upload_url"],
                "expires_at": kafka_data["expires_at"],
            }
        )

    @action(
        detail=True,
        methods=["delete"],
        url_path="attachment/delete",
        permission_classes=[TaskAttachmentPermission],
    )
    def delete_attachment(self, request, *args, **kwargs):
        """
        Delete attachment for the task.
        """
        task = self.get_object()

        if not hasattr(task, "attachment"):
            return Response(
                {"detail": "No attachment found for this task."}, status=status.HTTP_404_NOT_FOUND
            )

        attachment = task.attachment
        s3_key = attachment.file_url.split("/")[-1]

        message = {
            "event_type": "DELETE_FILE_REQUEST",
            "file_type": "task_attachment",
            "associated_id": str(task.id),
            "s3_key": s3_key,
        }

        kafka_manager = KafkaManager()
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_FILE_TOPIC, message)

        kafka_manager.consume_messages(
            topics=[settings.KAFKA_FILE_TO_CORE_TOPIC],
            group_id="file_group",
            message_handler=MessageHandler.handle_delete_file_result,
            expected_request_id=request_id,
        )

        attachment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["CRUD For Role Entity"])
class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsSafeOrCreatorWithProjectOrSuperUser]


@extend_schema(tags=["Reading For The Permission Entity"])
class PermissionViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, GenericViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [IsAuthenticated]


@extend_schema(tags=["CRUD For The Entity Of Links Between Projects And Users"])
class ProjectUserViewSet(viewsets.ModelViewSet):
    queryset = ProjectUser.objects.all()
    serializer_class = ProjectUserSerializer
    permission_classes = [ProjectUserPermission]


@extend_schema(tags=["User Registration"])
class UserRegistrationViewSet(mixins.CreateModelMixin, GenericViewSet):
    queryset = get_user_model().objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes: List[Type[BasePermission]] = []


@extend_schema(tags=["Token Verification"])
class TokenVerificationAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def get(self, _request, token):
        """
        Verify email token via Kafka communication.
        """

        kafka_manager = KafkaManager()
        message = {
            "token": str(token),
            "event_type": "VERIFY_EMAIL_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)

        detail = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=MessageHandler.handle_token_verification_result,
            expected_request_id=request_id,
        )

        return Response({"detail": detail}, status=status.HTTP_200_OK)


@extend_schema(tags=["Authorization"])
class AuthorizationAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """
        Authenticate user via Kafka communication.
        """
        serializer = AuthorizationSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        validated_data = serializer.validated_data

        kafka_manager = KafkaManager()
        message = {
            **validated_data,
            "event_type": "LOGIN_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=MessageHandler.handle_login_result,
            expected_request_id=request_id,
        )

        return Response(data=result_data, status=status.HTTP_200_OK)


@extend_schema(tags=["Refresh Token (JWT)"])
class RefreshAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """
        Refresh tokens via Kafka communication.
        """
        serializer = RefreshSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        validated_data = serializer.validated_data

        kafka_manager = KafkaManager()
        message = {
            **validated_data,
            "event_type": "TOKEN_REFRESH_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=MessageHandler.handle_refresh_result,
            expected_request_id=request_id,
        )

        return Response(data=result_data, status=status.HTTP_200_OK)


@extend_schema(tags=["Password Reset"])
class ResetAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """Initiate password reset via Kafka."""
        serializer = ResetSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        validated_data = serializer.validated_data

        kafka_manager = KafkaManager()
        message = {
            **validated_data,
            "event_type": "PASSWORD_RESET_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=MessageHandler.handle_password_reset_initialization_result,
            expected_request_id=request_id,
        )

        return Response(data=result_data, status=status.HTTP_200_OK)


@extend_schema(tags=["Password Reset"])
class ResetConfirmAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request, token):
        """
        Confirm password reset via Kafka communication.
        """
        serializer = ResetConfirmSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        validated_data = serializer.validated_data

        kafka_manager = KafkaManager()
        message = {
            **validated_data,
            "token": str(token),
            "event_type": "PASSWORD_RESET_CONFIRM_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=MessageHandler.handle_password_reset_confirm_result,
            expected_request_id=request_id,
        )

        return Response(data=result_data, status=status.HTTP_200_OK)


@extend_schema(tags=["Resend Verification Token"])
class ResendVerificationAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """
        Resend verification email via Kafka communication.
        """
        serializer = ResendVerificationSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        validated_data = serializer.validated_data

        kafka_manager = KafkaManager()
        message = {
            **validated_data,
            "event_type": "RESEND_VERIFICATION_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=MessageHandler.handle_resend_verification_result,
            expected_request_id=request_id,
        )

        return Response(data=result_data, status=status.HTTP_200_OK)


@extend_schema(
    tags=[
        "RUD For User Entity/"
        "Setting And Removing User Avatar/"
        "Retrieving User Statistics And Related Projects"
    ]
)
class UserViewSet(
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    GenericViewSet,
):
    queryset = get_user_model().objects.all()
    serializer_class = UserSerializer
    permission_classes = [UserPermission]
    pagination_class = StandardPagination

    @staticmethod
    def _get_kafka_result(
        message, handler, sending_topic=None, receiving_topic=None, group_id=None
    ):
        """Common method for working with Kafka"""
        return get_kafka_result(
            message=message,
            handler=handler,
            sending_topic=sending_topic,
            receiving_topic=receiving_topic,
            group_id=group_id,
        )

    def _get_user_data_from_kafka(self, user_id, event_type):
        """Fetch user data from Kafka"""
        message = {
            "user_id": str(user_id),
            "event_type": event_type,
        }
        return self._get_kafka_result(message, MessageHandler.handle_get_user_result)

    def _get_users_data_from_kafka(self, **kwargs):
        """Fetch paginated/filtered users list from Kafka"""
        message = {"event_type": "GET_USERS_REQUEST", **kwargs}
        return self._get_kafka_result(message, MessageHandler.handle_get_users_result)

    @staticmethod
    def _get_user_data_from_db(user_ids):
        """Fetch user data from database"""
        user_model = get_user_model()
        many = isinstance(user_ids, (list, tuple))
        queryset = (
            user_model.objects.filter(id__in=user_ids)
            if many
            else user_model.objects.get(id=user_ids)
        )
        serializer = UserRegistrationSerializer(queryset, many=many)
        return serializer.data

    def _combine_user_data(self, user_id):
        """Merge Kafka and DB data for single user"""
        kafka_data = self._get_user_data_from_kafka(user_id, "GET_USER_REQUEST")
        db_data = self._get_user_data_from_db(user_id)
        return {**kafka_data, **db_data}

    def _combine_users_data(self, kafka_result):
        """Merge Kafka and DB data for multiple users"""
        user_ids = [user["id"] for user in kafka_result["users"]]
        db_data = self._get_user_data_from_db(user_ids)

        kafka_dict = {user["id"]: user for user in kafka_result["users"]}
        db_dict = {user["id"]: user for user in db_data}

        return [{**kafka_dict[user_id], **db_dict.get(user_id, {})} for user_id in kafka_dict]

    @staticmethod
    def _validate_serializer(serializer):
        """Handle serializer validation"""
        if not serializer.is_valid():
            raise ValidationError(serializer.errors)
        return serializer

    def _get_user_response(self, user_id):
        """Common response handler for single user endpoints"""
        combined_data = self._combine_user_data(user_id)
        serializer = self._validate_serializer(self.get_serializer(data=combined_data))
        return Response(serializer.validated_data)

    def retrieve(self, request, *args, **kwargs):
        """Retrieve a single user instance"""
        user_id = self.get_object().id
        return self._get_user_response(user_id)

    @action(detail=False, methods=["get"], url_path="me", permission_classes=[IsAuthenticated])
    def me(self, request, *args, **kwargs):
        """Get current authenticated user details"""
        return self._get_user_response(request.user.id)

    @action(
        detail=False,
        methods=["post"],
        url_path="me/avatar/upload",
        permission_classes=[IsAuthenticated],
    )
    def upload_avatar(self, request, *args, **kwargs):
        """Upload avatar for the current authenticated user."""
        user = request.user
        user_id = user.id
        content_type = request.data.get("content_type")
        message = {
            "event_type": "UPLOAD_URL_REQUEST",
            "file_type": "avatar",
            "associated_id": str(user_id),
            "content_type": content_type,
        }
        kafka_data = self._get_kafka_result(
            message,
            MessageHandler.handle_generate_upload_url_result,
            settings.KAFKA_CORE_TO_FILE_TOPIC,
            settings.KAFKA_FILE_TO_CORE_TOPIC,
            "file_group",
        )
        s3_key = kafka_data["s3_key"]
        public_url = f"{settings.S3_PUBLIC_URL}/{settings.S3_BUCKET_NAME}/{s3_key}"
        user.avatar_url = public_url
        user.save()

        return Response(
            {
                "upload_url": kafka_data["upload_url"],
                "expires_at": kafka_data["expires_at"],
            }
        )

    @action(
        detail=False,
        methods=["delete"],
        url_path="me/avatar/delete",
        permission_classes=[IsAuthenticated],
    )
    def delete_avatar(self, request, *args, **kwargs):
        """Delete the current authenticated user's avatar."""
        user = request.user
        user_id = user.id

        if not user.avatar_url:
            return Response({"detail": "Avatar not found."}, status=status.HTTP_404_NOT_FOUND)

        message = {
            "event_type": "DELETE_FILE_REQUEST",
            "file_type": "avatar",
            "associated_id": str(user_id),
            "s3_key": user.avatar_url.split("/")[-1],
        }

        self._get_kafka_result(
            message,
            MessageHandler.handle_delete_file_result,
            sending_topic=settings.KAFKA_CORE_TO_FILE_TOPIC,
            receiving_topic=settings.KAFKA_FILE_TO_CORE_TOPIC,
            group_id="file_group",
        )

        user.avatar_url = None
        user.save(update_fields=["avatar_url"])

        return Response(status=status.HTTP_204_NO_CONTENT)

    def list(self, request, *args, **kwargs):
        """Retrieve paginated/filtered users list"""
        params = self._parse_list_query_params(request)

        kafka_result = self._get_users_data_from_kafka(**params)
        combined_data = self._combine_users_data(kafka_result)

        serializer = self._validate_serializer(self.get_serializer(data=combined_data, many=True))

        return Response(
            {
                "page": kafka_result["page"],
                "size": kafka_result["size"],
                "total": kafka_result["total"],
                "users": serializer.validated_data,
            }
        )

    @staticmethod
    def _parse_list_query_params(request):
        """Parse and validate query parameters"""
        serializer = UsersQueryParamsSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def update(self, request, *args, **kwargs):
        """
        Update a user instance by combining Kafka and database data.
        Handles validation, updates the user in the database, sends a Kafka message,
        and returns the updated user data.
        """
        user_instance = self.get_object()
        user_id = user_instance.id
        serializer = UserUpdateSerializer(instance=user_instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        message = {
            "event_type": "UPDATE_USER_REQUEST",
            "user_id": str(user_id),
            "username": serializer.validated_data.get("username"),
        }
        kafka_data = self._get_kafka_result(message, MessageHandler.handle_update_user_result)
        db_data = self._get_user_data_from_db(user_id)
        serializer = self._validate_serializer(self.get_serializer(data={**kafka_data, **db_data}))
        return Response(serializer.validated_data)

    def destroy(self, request, *args, **kwargs):
        """
        Delete a user instance by sending a DELETE_USER_REQUEST
        to Kafka and removing the user from the database.
        """
        user_instance = self.get_object()
        user_id = user_instance.id
        message = {
            "event_type": "DELETE_USER_REQUEST",
            "user_id": str(user_id),
        }
        self._get_kafka_result(message, MessageHandler.handle_delete_user_result)
        user_instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=False,
        methods=["get"],
        url_path="me/stats",
        permission_classes=[IsAuthenticated],
    )
    def get_user_project_stats(self, request, *args, **kwargs):
        """Request and return user project statistics via Kafka."""
        user = request.user
        user_id = user.id
        # project_ids = list(user.projects.values_list('id', flat=True))
        project_ids = [
            str(project_id) for project_id in user.projects.values_list("id", flat=True)
        ]
        message = {
            "event_type": "REQUEST_USER_PROJECT_STATS",
            "user_id": str(user_id),
            "project_ids": project_ids,
        }
        kafka_result = self._get_kafka_result(
            message,
            MessageHandler.handle_get_user_project_stats_result,
            sending_topic=settings.KAFKA_CORE_TO_ANALYTICS_TOPIC,
            receiving_topic=settings.KAFKA_ANALYTICS_TO_CORE_TOPIC,
            group_id="analytics_stats_group",
        )
        return Response(kafka_result)


@extend_schema(tags=["CRD For Invitation Entity/Acceptance Of Invitation"])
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

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsInvitedUser],
        serializer_class=InvitationAcceptSerializer,
    )
    def accept(self, request, *args, **kwargs):  # pylint: disable=W0613
        """
        Accepts the invitation if it is valid and not expired.
        The request body must contain a valid token.
        """
        invitation = self.get_object()

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        provided_token = serializer.validated_data["token"]

        if invitation.token != provided_token:
            return Response({"error": "Invalid token"}, status=status.HTTP_400_BAD_REQUEST)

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
