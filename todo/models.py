import uuid
from typing import List

from django.db import models
from rest_framework.exceptions import ValidationError


class User(models.Model):
    id = models.UUIDField(primary_key=True)
    email = models.EmailField(
        help_text=(
            "User email populated passively from auth service."
            "No validation constraints applied."
        )
    )
    avatar_url = models.URLField(null=True, blank=True)
    is_staff = models.BooleanField(default=False)

    USERNAME_FIELD = "id"
    REQUIRED_FIELDS: List[str] = []

    def __str__(self):
        """
        Return a string representation of the User instance.
        """
        return f"User: {self.id}"

    @property
    def is_anonymous(self):
        """
        Check if the user is anonymous.
        """
        return False

    @property
    def is_authenticated(self):
        """
        Check if the user is authenticated.
        """
        return True


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    logo_url = models.URLField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    users = models.ManyToManyField(User, through="ProjectUser", related_name="projects")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="created_projects")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Project: {self.name}"


class ProjectUser(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    role = models.ForeignKey("Role", on_delete=models.PROTECT)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-joined_at"]
        constraints = [
            models.UniqueConstraint(fields=["project", "user"], name="unique_project_user")
        ]

    def __str__(self):
        return f"ProjectUser: {self.user.id} - {self.project.name} " f"(role: {self.role.name})"


class Task(models.Model):
    STATUS_TO_DO = "to_do"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_ON_HOLD = "on_hold"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = {
        STATUS_TO_DO: "To Do",
        STATUS_IN_PROGRESS: "In Progress",
        STATUS_ON_HOLD: "On Hold",
        STATUS_COMPLETED: "Completed",
        STATUS_CANCELLED: "Cancelled",
    }

    PRIORITY_LOW = "low"
    PRIORITY_MEDIUM = "medium"
    PRIORITY_HIGH = "high"
    PRIORITY_URGENT = "urgent"

    PRIORITY_CHOICES = {
        PRIORITY_LOW: "Low",
        PRIORITY_MEDIUM: "Medium",
        PRIORITY_HIGH: "High",
        PRIORITY_URGENT: "Urgent",
    }

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default=STATUS_TO_DO)
    priority = models.CharField(max_length=50, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM)
    deadline = models.DateTimeField(null=True, blank=True)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="tasks")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="created_tasks")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_notification_sent = models.BooleanField(default=False, editable=False)
    performers = models.ManyToManyField(
        User, through="TaskAssignment", related_name="assigned_tasks"
    )
    subscribers = models.ManyToManyField(
        User, through="TaskSubscription", related_name="subscriptions"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Task: {self.title}"


class TaskAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-assigned_at"]
        constraints = [
            models.UniqueConstraint(fields=["task", "user"], name="unique_task_assignment")
        ]

    def __str__(self):
        return f"TaskAssignment: {self.task.title} - {self.user.id}"


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="task_notifications")
    message = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)
    is_sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["-sent_at"]

    def __str__(self):
        return f"Notification: {self.task.title} - {self.recipient.id}"


class Invitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="invitations")
    invited_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_invitations")
    invited_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="received_invitations"
    )
    role = models.ForeignKey(
        "Role",
        on_delete=models.CASCADE,
        help_text="The role assigned to the invited user in the project.",
    )
    token = models.CharField(max_length=255)
    expires_at = models.DateTimeField()
    accepted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    is_sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"Invitation: from {self.invited_by.id} to {self.invited_user.id} "
            f"on {self.project.name} as {self.role.name}"
        )


class Attachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.OneToOneField(Task, on_delete=models.CASCADE, related_name="attachment")
    file_url = models.URLField()

    def __str__(self):
        return f"Attachment: to {self.task.title}"


class TaskSubscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["task", "user"], name="unique_task_subscription")
        ]

    def __str__(self):
        return f"TaskSubscription: of {self.user.id} to {self.task.title}"


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50, unique=True)
    permissions = models.ManyToManyField(
        "Permission", through="RolePermission", related_name="roles"
    )

    def __str__(self):
        return f"Role: {self.name}"


class Permission(models.Model):
    CREATE = "C"
    READ = "R"
    UPDATE = "U"
    DELETE = "D"
    EDIT_FIELD = "EF"
    NULLIFY_FIELD = "NF"
    ACTION_CHOICES = {
        CREATE: "Create",
        READ: "Read",
        UPDATE: "Update",
        DELETE: "Delete",
        EDIT_FIELD: "Edit Field",
        NULLIFY_FIELD: "Nullify Field",
    }

    FIELD_ACTIONS = {EDIT_FIELD, NULLIFY_FIELD}

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    target_model = models.CharField(max_length=50)
    field_name = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["action", "target_model", "field_name"],
                name="unique_permission_with_field",
            ),
            models.UniqueConstraint(
                fields=["action", "target_model"],
                condition=models.Q(field_name__isnull=True),
                name="unique_permission_without_field",
            ),
        ]

    def clean(self):
        if self.action in self.FIELD_ACTIONS and not self.field_name:
            raise ValidationError("Field name must be specified for field-related actions.")
        if self.action not in self.FIELD_ACTIONS and self.field_name:
            raise ValidationError("Field name must not be specified for object-related actions.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        action_display = self.ACTION_CHOICES.get(self.action, self.action)
        return (
            f"Permission: {action_display} {self.target_model}"
            f'{" " + self.field_name if self.field_name else ""}'
        )


class RolePermission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "permission"], name="unique_role_permission")
        ]

    def __str__(self):
        return f"RolePermission: {self.role.name} - {self.permission}"


class TaskExecutionLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="execution_logs")
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField(null=True, blank=True)
    performers = models.ManyToManyField(User)
    cancelled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_time"]

    def __str__(self):
        """Return string representation of the task execution log (task title and start time)."""
        return f"Execution log for {self.task.title} ({self.start_time})"

    @property
    def duration(self):
        """Calculate and return the duration between start_time and end_time if available."""
        if self.end_time:
            return self.end_time - self.start_time
        return None
