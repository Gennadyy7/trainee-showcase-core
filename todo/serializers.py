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
    permission_ids = serializers.PrimaryKeyRelatedField(
        queryset=Permission.objects.all(), many=True, source="permissions", required=False
    )

    class Meta:
        model = Role
        fields = ["id", "name", "permissions"]

    @atomic
    def create(self, validated_data):
        """
        Creates a new Role instance and assigns permissions.

        Logic:
        1. Extracts permission IDs from validated data.
        2. Creates a new Role object with the remaining data.
        3. Sets the specified permissions for the role.

        Parameters:
            validated_data (dict): The validated data to create the Role.

        Returns:
            Role: The newly created Role instance.
        """
        permissions = validated_data.pop("permission_ids", [])
        role = Role.objects.create(**validated_data)
        role.permissions.set(permissions)
        return role

    @atomic
    def update(self, instance, validated_data):
        """
        Updates an existing Role instance and modifies its permissions.

        Logic:
        1. Extracts permission IDs from validated data.
        2. Updates the role's name if provided.
        3. Replaces the role's permissions with the specified ones.
        4. Saves the updated instance.

        Parameters:
            instance (Role): The Role instance to update.
            validated_data (dict): The validated data to update the Role.

        Returns:
            Role: The updated Role instance.
        """
        permissions = validated_data.pop("permission_ids", [])
        instance.name = validated_data.get("name", instance.name)
        instance.permissions.set(permissions)
        instance.save()
        return instance


class AddUserToProjectSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(write_only=True)
    role_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = ProjectUser
        fields = ["id", "user_id", "role_id", "is_creator", "project", "joined_at"]
        read_only_fields = ["is_creator"]

    def create(self, validated_data):
        """
        Creates a new ProjectUser instance and associates a user with a project.

        Logic:
        1. Extracts user ID and role ID from validated data.
        2. Creates a new ProjectUser object with `is_creator` set to False.
        3. Associates the user, role, and project (provided via context) with the new instance.

        Parameters:
            validated_data (dict): The validated data containing user_id and role_id.

        Returns:
            ProjectUser: The newly created ProjectUser instance.
        """
        user = validated_data.pop("user_id")
        role = validated_data.pop("role_id")

        project_user = ProjectUser.objects.create(
            user=user,
            role=role,
            is_creator=False,
            **validated_data,
        )
        return project_user
