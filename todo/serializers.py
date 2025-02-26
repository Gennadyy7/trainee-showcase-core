from django.contrib.auth import get_user_model
from django.db.transaction import atomic
from rest_framework import serializers

from todo.models import Permission, Project, ProjectUser, Role, Task


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = "__all__"


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = "__all__"


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "action", "target_model", "field_name"]


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "name", "permissions"]

    @atomic
    def create(self, validated_data):
        """
        ...
        """
        # permissions = validated_data.pop("permissions", [])
        role = Role.objects.create(**validated_data)
        # role.permissions.set(permissions)
        return role

    @atomic
    def update(self, instance, validated_data):
        """
        ...
        """
        permissions = validated_data.pop("permission_ids", [])
        instance.name = validated_data.get("name", instance.name)
        instance.permissions.set(permissions)
        instance.save()
        return instance


class ProjectUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectUser
        fields = ["id", "user", "role", "is_creator", "project", "joined_at"]
        read_only_fields = ["is_creator"]

    def create(self, validated_data):
        """
        ...
        """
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
