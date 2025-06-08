import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from core.kafka_utils import KafkaManager
from todo.message_handlers import handle_user_created
from todo.models import Invitation, Permission, Project, ProjectUser, Role, Task
from todo.tasks import send_invitation_email


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = "__all__"
        read_only_fields = ["created_by", "logo_url"]


class UserSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    avatar_url = serializers.CharField(
        allow_null=True, read_only=True
    )  # In the future, return a URLField
    is_staff = serializers.BooleanField()

    email = serializers.EmailField(read_only=True)
    username = serializers.CharField(max_length=150)
    created_at = serializers.DateTimeField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    is_superuser = serializers.BooleanField()
    confirmed_at = serializers.DateTimeField(allow_null=True, read_only=True)
    last_login = serializers.DateTimeField(allow_null=True, read_only=True)

    is_anonymous = serializers.SerializerMethodField()
    is_authenticated = serializers.SerializerMethodField()

    class Meta:
        fields = [
            "id",
            "avatar_url",
            "is_staff",
            "email",
            "username",
            "created_at",
            "is_active",
            "is_superuser",
            "confirmed_at",
            "last_login",
            "is_anonymous",
            "is_authenticated",
        ]


class TaskSerializer(serializers.ModelSerializer):
    deadline = serializers.DateTimeField(
        format="%Y-%m-%d %H:%M", input_formats=["%Y-%m-%d %H:%M"], required=False, allow_null=True
    )
    performers = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.all(), many=True, required=False
    )
    subscribers = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.all(), many=True, required=False
    )
    attachment_url = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id",
            "deadline",
            "performers",
            "subscribers",
            "title",
            "description",
            "status",
            "priority",
            "created_at",
            "updated_at",
            "is_notification_sent",
            "project",
            "created_by",
            "attachment_url",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
            "attachment_url",
        ]

    @staticmethod
    def get_attachment_url(obj):
        """Get the file URL of the task's
        attachment or None if no attachment exists."""
        if hasattr(obj, "attachment"):
            return obj.attachment.file_url
        return None

    def validate_performers(self, value):
        """
        Verifies that only project participants can be designated as task performers.
        """
        project = self.initial_data.get("project")
        if not project:
            return value

        project_users = ProjectUser.objects.filter(project=project).values_list("user", flat=True)
        for user in value:
            if user.id not in project_users:
                raise serializers.ValidationError(
                    f"User {user.id} is not a member of project {project}"
                )
        return value


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "action", "target_model", "field_name"]


class RoleSerializer(serializers.ModelSerializer):
    permissions = serializers.PrimaryKeyRelatedField(queryset=Permission.objects.all(), many=True)

    class Meta:
        model = Role
        fields = ["id", "name", "permissions"]

    def update(self, instance, validated_data):
        """Update role instance with new name and permissions."""
        permission_ids = validated_data.get("permissions")
        instance.name = validated_data.get("name", instance.name)

        if permission_ids:
            permission_objects = Permission.objects.filter(id__in=permission_ids)
            instance.permissions.set(permission_objects)

        instance.save()
        return instance


class ProjectUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectUser
        fields = ["id", "user", "role", "project", "joined_at"]


class UserRegistrationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True, max_length=255, write_only=True)
    username = serializers.CharField(required=True, min_length=3, max_length=150, write_only=True)
    password = serializers.CharField(required=True, min_length=8, max_length=150, write_only=True)
    avatar_url = serializers.URLField(required=False, allow_null=True, read_only=True)

    class Meta:
        model = get_user_model()
        fields = "__all__"
        read_only_fields = ["id", "is_staff"]

    def create(self, validated_data):
        """
        Create a new user by sending a Kafka message and processing the response.
        """
        kafka_manager = KafkaManager()
        message = {
            **validated_data,
            "event_type": "USER_CREATION_REQUEST",
        }
        request_id = kafka_manager.send_message(settings.KAFKA_CORE_TO_AUTH_TOPIC, message)

        user_instance = kafka_manager.consume_messages(
            topics=[settings.KAFKA_AUTH_TO_CORE_TOPIC],
            group_id="temp_group",
            message_handler=handle_user_created,
            expected_request_id=request_id,
        )

        if not user_instance:
            raise ValidationError("Failed to create an instance of the user shadow.")
        return user_instance


class InvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invitation
        fields = "__all__"
        read_only_fields = [
            "id",
            "token",
            "expires_at",
            "accepted",
            "created_at",
            "is_sent",
            "invited_by",
        ]

    def validate(self, data):
        """
        Validate that the invited user does not already have the specified role in the project.
        """
        invited_user = data.get("invited_user")
        project = data.get("project")

        if ProjectUser.objects.filter(user=invited_user, project=project).exists():
            raise serializers.ValidationError(
                {"error": "User already has the role in the project"}
            )
        return data

    def create(self, validated_data):
        """
        Adds data for the token and expiration time before saving the invitation object.
        Also sets the `invited_by` field to the current user.
        """
        request = self.context.get("request")

        validated_data["token"] = secrets.token_urlsafe(32)
        validated_data["expires_at"] = timezone.now() + timedelta(
            days=settings.INVITATION_EXPIRATION_DELTA
        )
        validated_data["invited_by"] = request.user
        invitation = super().create(validated_data)
        send_invitation_email.delay(invitation.id)
        return invitation


class AuthorizationSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True, max_length=255)
    password = serializers.CharField(required=True, min_length=8, max_length=150)


class RefreshSerializer(serializers.Serializer):
    refresh_token = serializers.CharField(required=True, max_length=255)


class ResetSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True, max_length=255)


class ResetConfirmSerializer(serializers.Serializer):
    new_password = serializers.CharField(required=True, min_length=8)


class ResendVerificationSerializer(ResetSerializer):
    pass


class UsersQueryParamsSerializer(serializers.Serializer):
    page = serializers.IntegerField(required=False, allow_null=True)
    size = serializers.IntegerField(required=False, allow_null=True)
    username = serializers.CharField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False, allow_null=True)
    is_superuser = serializers.BooleanField(required=False, allow_null=True)
    sort = serializers.CharField(required=False, allow_null=True)


class UserUpdateSerializer(serializers.Serializer):
    username = serializers.CharField(
        max_length=150,
        required=False,
        allow_null=True,
    )
    avatar_url = serializers.URLField(
        required=False,
        allow_null=True,
    )

    def update(self, instance, validated_data):
        """
        Update the user instance with new avatar_url or username if provided.
        """
        if "avatar_url" in validated_data:
            instance.avatar_url = validated_data["avatar_url"]
            instance.save()
        return instance
