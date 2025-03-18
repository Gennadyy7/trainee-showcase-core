import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from todo.models import Invitation, Permission, Project, ProjectUser, Role, Task
from todo.tasks import send_invitation_email


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = "__all__"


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

    class Meta:
        model = Task
        fields = "__all__"
        read_only_fields = ["created_by"]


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
        permission_ids = validated_data.pop("permissions", None)
        instance.name = validated_data.get("name", instance.name)

        if permission_ids:
            permission_objects = Permission.objects.filter(id__in=permission_ids)
            instance.permissions.set(permission_objects)

        instance.save()
        return instance


class ProjectUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectUser
        fields = ["id", "user", "role", "is_creator", "project", "joined_at"]
        read_only_fields = ["is_creator"]

    def create(self, validated_data):
        """Create ProjectUser instance with default is_creator=False."""
        project_user = ProjectUser.objects.create(
            is_creator=False,
            **validated_data,
        )
        return project_user


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = get_user_model()
        fields = [
            "id",
            "password",
            "is_superuser",
            "first_name",
            "last_name",
            "is_staff",
            "email",
            "username",
            "date_joined",
            "avatar_url",
        ]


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
