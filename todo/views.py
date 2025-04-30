from typing import List, Type

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.db.transaction import atomic
from django.utils import timezone
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ParseError
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet

from core.kafka_utils import KafkaManager
from todo.filters import TaskFilterBackend
from todo.message_handlers import (
    handle_get_user_result,
    handle_get_users_result,
    handle_login_result,
    handle_password_reset_confirm_result,
    handle_password_reset_initialization_result,
    handle_refresh_result,
    handle_resend_verification_result,
    handle_token_verification_result,
)
from todo.models import (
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
    IsSafeOrSuperUser,
    ProjectPermission,
    ProjectUserPermission,
    TaskPermission,
    UserPermission,
)
from todo.serializers import (
    AuthorizationSerializer,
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


class UserRegistrationViewSet(mixins.CreateModelMixin, GenericViewSet):
    queryset = get_user_model().objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes: List[Type[BasePermission]] = []


class TokenVerificationAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def get(self, _request, token):
        """
        Verify email token via Kafka communication.
        """
        print("CORE: Будет отправлен данный токен", token)

        kafka_manager = KafkaManager()
        message = {
            "token": str(token),
            "event_type": "VERIFY_EMAIL_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)
        print("CORE: Сообщение отправлено", message)

        detail = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_token_verification_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", detail)

        return Response({"detail": detail}, status=status.HTTP_200_OK)


class AuthorizationAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """
        Authenticate user via Kafka communication.
        """
        print("CORE: Будут отправлены такие данные авторизации", request.data)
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
        print("CORE: Сообщение отправлено", message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_login_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", result_data)

        return Response(data=result_data, status=status.HTTP_200_OK)


class RefreshAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """
        Refresh tokens via Kafka communication.
        """
        print("CORE: Будут отправлены такие данные обновления токенов", request.data)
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
        print("CORE: Сообщение отправлено", message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_refresh_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", result_data)

        return Response(data=result_data, status=status.HTTP_200_OK)


class ResetAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """Initiate password reset via Kafka."""
        print("CORE: Будут отправлены такие данные сброса пароля", request.data)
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
        print("CORE: Сообщение отправлено", message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_password_reset_initialization_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", result_data)

        return Response(data=result_data, status=status.HTTP_200_OK)


class ResetConfirmAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request, token):
        """
        Confirm password reset via Kafka communication.
        """
        print("CORE: Будут отправлены такие данные подтверждения сброса пароля", request.data)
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
        print("CORE: Сообщение отправлено", message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_password_reset_confirm_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", result_data)

        return Response(data=result_data, status=status.HTTP_200_OK)


class ResendVerificationAPIView(APIView):
    permission_classes: List[Type[BasePermission]] = []

    def post(self, request):
        """
        Resend verification email via Kafka communication.
        """
        print(
            "CORE: Будут отправлены такие данные для повторной отправки письма верификации",
            request.data,
        )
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
        print("CORE: Сообщение отправлено", message)

        result_data = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_resend_verification_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", result_data)

        return Response(data=result_data, status=status.HTTP_200_OK)


# class GetMeAPIView(APIView):
#     def get(self, request):
#         """
#         Handle GET request to retrieve the current user's details.
#         """
#         print("Вход в функцию запроса get для me")
#         user_id = request.user.id
#
#         kafka_manager = KafkaManager()
#         message = {
#             "user_id": str(user_id),
#             "event_type": "GET_ME_REQUEST",
#         }
#         request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)
#         print("CORE: Сообщение отправлено", message)
#
#         user_data_left = kafka_manager.consume_messages(
#             topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
#             group_id="temp_group",
#             message_handler=handle_get_me_result,
#             expected_request_id=request_id,
#         )
#         print("CORE: Сообщение получено:", user_data_left)
#
#         user_model = get_user_model()
#         user_data_right = user_model.objects.get(id=user_id)
#         serializer = UserRegistrationSerializer(user_data_right)
#         user_data_right_dict = serializer.data
#         print("user_data_right_dict", user_data_right_dict)
#
#         combined_data = {**user_data_left, **user_data_right_dict}
#
#         serializer = UserSerializer(data=combined_data)
#         if not serializer.is_valid():
#             return Response(serializer.errors, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
#         validated_data = serializer.validated_data
#
#         return Response(validated_data)


class UserViewSet(viewsets.ModelViewSet):
    queryset = get_user_model().objects.all()
    serializer_class = UserSerializer
    permission_classes = [UserPermission]
    pagination_class = StandardPagination

    @staticmethod
    def _get_user_data_from_kafka(user_id, event_type):
        """Get user data from Kafka."""
        kafka_manager = KafkaManager()
        message = {
            "user_id": str(user_id),
            "event_type": event_type,
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)
        print("CORE: Сообщение отправлено", message)

        user_data_left = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_get_user_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", user_data_left)

        return user_data_left

    @staticmethod
    def _get_users_data_from_kafka(
        page=1,
        size=10,
        username=None,
        is_active=None,
        is_superuser=None,
        sort=None,
    ):
        """Get paginated and filtered list of users from Kafka."""
        kafka_manager = KafkaManager()
        message = {
            "event_type": "GET_USERS_REQUEST",
            "page": page,
            "size": size,
            "username": username,
            "is_active": is_active,
            "is_superuser": is_superuser,
            "sort": sort,
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)
        print("CORE: Сообщение отправлено", message)

        kafka_result = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_get_users_result,
            expected_request_id=request_id,
        )
        print("CORE: Сообщение получено:", kafka_result)

        return kafka_result

    @staticmethod
    def _get_user_data_from_db(user_ids):
        """Get user data from database."""
        user_model = get_user_model()
        match user_ids:
            case list() | tuple():
                users_qs = user_model.objects.filter(id__in=user_ids)
                serializer = UserRegistrationSerializer(users_qs, many=True)
            case _:
                user_obj = user_model.objects.get(id=user_ids)
                serializer = UserRegistrationSerializer(user_obj)
        return serializer.data

    def _combine_user_data(self, user_id):
        """Combine user data from Kafka and database."""
        user_data_left = self._get_user_data_from_kafka(user_id, "GET_USER_REQUEST")
        user_data_right = self._get_user_data_from_db(user_id)
        combined_data = {**user_data_left, **user_data_right}
        return combined_data

    def retrieve(self, request, *args, **kwargs):
        """Retrieve a single user instance."""
        print("Вход в функцию retrieve")
        instance = self.get_object()
        user_id = instance.id
        combined_data = self._combine_user_data(user_id)
        print("combined_data", combined_data)
        serializer = self.get_serializer(data=combined_data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response(serializer.validated_data)

    @action(
        detail=False,
        methods=["get"],
        url_path="me",
        url_name="me",
        permission_classes=[IsAuthenticated],
    )
    def me(self, request, *args, **kwargs):
        """Get current authenticated user's details."""
        print("Вход в функцию me")
        user_id = request.user.id
        combined_data = self._combine_user_data(user_id)
        print("combined_data", combined_data)
        serializer = self.get_serializer(data=combined_data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response(serializer.validated_data)

    def list(self, request, *args, **kwargs):
        """Retrieve a paginated and filtered list of users."""
        print("Вход в функцию list")

        serializer = UsersQueryParamsSerializer(data=request.query_params)
        if not serializer.is_valid():
            raise ParseError(serializer.errors)

        validated_data = serializer.validated_data
        page = validated_data.get("page")
        size = validated_data.get("size")
        username = validated_data.get("username")
        is_active = validated_data.get("is_active")
        is_superuser = validated_data.get("is_superuser")
        sort = validated_data.get("sort")

        kafka_result = self._get_users_data_from_kafka(
            page=page,
            size=size,
            username=username,
            is_active=is_active,
            is_superuser=is_superuser,
            sort=sort,
        )
        print("kafka_result:", kafka_result)

        users_data_left = kafka_result.get("users")
        users_data_right = self._get_user_data_from_db(
            [user.get("id") for user in users_data_left]
        )

        user_data_left_dict = {user["id"]: user for user in users_data_left}
        user_data_right_dict = {user["id"]: user for user in users_data_right}

        combined_data_list = []
        for user_id in user_data_left_dict:
            combined_user = {
                **user_data_left_dict[user_id],
                **user_data_right_dict.get(user_id, {}),
            }
            combined_data_list.append(combined_user)

        print("combined_data_list:", combined_data_list)

        serializer = self.get_serializer(data=combined_data_list, many=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        response_data = {
            "page": kafka_result.get("page"),
            "size": kafka_result.get("size"),
            "total": kafka_result.get("total"),
            "users": serializer.validated_data,
        }
        return Response(response_data)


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
