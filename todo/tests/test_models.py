from datetime import timedelta
from uuid import UUID

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError

from todo.models import (
    Attachment,
    Invitation,
    Notification,
    Permission,
    Project,
    ProjectUser,
    Role,
    RolePermission,
    Task,
    TaskAssignment,
    TaskSubscription,
)


@pytest.mark.django_db
class TestUserModel:
    def test_user_creation(self):
        """Test successful user creation with valid data and check UUID generation."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="testuser", email="test@example.com", password="12345"
        )
        assert user.username == "testuser"
        assert user.email == "test@example.com"
        assert user.check_password("12345")
        assert isinstance(user.id, UUID)
        assert user.date_joined is not None
        assert user.date_joined <= now()

    def test_unique_username(self):
        """Test username uniqueness constraint during user creation."""
        user_class = get_user_model()
        user_class.objects.create_user(
            username="testuser", email="test1@example.com", password="12345"
        )
        with pytest.raises(IntegrityError):
            user_class.objects.create_user(
                username="testuser", email="test2@example.com", password="12345"
            )

    def test_unique_email(self):
        """Test email uniqueness constraint during user creation."""
        user_class = get_user_model()
        user_class.objects.create_user(
            username="testuser1", email="test@example.com", password="12345"
        )
        with pytest.raises(IntegrityError):
            user_class.objects.create_user(
                username="testuser2", email="test@example.com", password="12345"
            )

    def test_avatar_url_optional(self):
        """Verify avatar URL field allows NULL values by default."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="testuser", email="test@example.com", password="12345"
        )
        assert user.avatar_url is None

    def test_str_representation(self):
        """Check __str__ returns correct user identifier format."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="testuser", email="test@example.com", password="12345"
        )
        assert str(user) == "User: testuser test@example.com"

    def test_ordering(self):
        """Verify default queryset ordering by latest first."""
        user_class = get_user_model()
        user1 = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        user2 = user_class.objects.create_user(
            username="user2", email="user2@example.com", password="12345"
        )
        users = user_class.objects.all()
        assert users[0] == user2
        assert users[1] == user1


@pytest.fixture
def user_f():
    """Fixture with test user data for new project instances"""
    user_class = get_user_model()
    return user_class.objects.create(username="testuser", email="test@example.com")


@pytest.mark.django_db
class TestProjectModel:
    def test_project_creation(self, user_f):
        """Test basic project instance creation with required fields."""
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        assert project.name == "Test Project"
        assert isinstance(project.id, UUID)
        assert project.description is None
        assert project.logo_url is None
        assert project.created_at is not None
        assert project.updated_at is not None
        assert project.created_at <= now()
        assert project.updated_at >= project.created_at

    def test_optional_fields(self, user_f):
        """Verify optional fields (description, logo) are properly stored."""
        project = Project.objects.create(
            name="Test Project",
            description="This is a test project",
            logo_url="https://example.com/logo.png",
            created_by=user_f,
        )
        assert project.description == "This is a test project"
        assert project.logo_url == "https://example.com/logo.png"

    def test_str_representation(self, user_f):
        """Check __str__ returns correct project identifier format."""
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        assert str(project) == "Project: Test Project"

    def test_ordering(self, user_f):
        """Verify default queryset ordering by latest first."""
        project1 = Project.objects.create(
            name="Project 1",
            created_by=user_f,
        )
        project2 = Project.objects.create(
            name="Project 2",
            created_by=user_f,
        )
        projects = Project.objects.all()
        assert projects[0] == project2
        assert projects[1] == project1

    def test_updated_at_on_save(self, user_f):
        """Check updated_at field auto-updates on model changes."""
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        initial_updated_at = project.updated_at

        project.name = "Updated Project"
        project.save()

        assert project.updated_at > initial_updated_at


@pytest.mark.django_db
class TestProjectUserModel:
    def test_project_user_creation(self, user_f):
        """Test successful creation of project-user relationship with all fields."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Admin")

        project_user = ProjectUser.objects.create(
            project=project,
            user=user,
            role=role,
        )

        assert isinstance(project_user.id, UUID)
        assert project_user.project == project
        assert project_user.user == user
        assert project_user.role == role
        assert project_user.joined_at is not None
        assert project_user.joined_at <= now()

    def test_unique_constraint(self, user_f):
        """Verify uniqueness constraint for project-user relationships."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Admin")

        ProjectUser.objects.create(project=project, user=user, role=role)

        with pytest.raises(IntegrityError):
            ProjectUser.objects.create(project=project, user=user, role=role)

    def test_str_representation(self, user_f):
        """Check __str__ returns detailed project-user relationship info."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Admin")

        project_user = ProjectUser.objects.create(
            project=project,
            user=user,
            role=role,
        )

        expected_str = f"ProjectUser: {user.username} - {project.name} " f"(role: {role.name})"
        assert str(project_user) == expected_str

    def test_ordering(self, user_f):
        """Verify default queryset ordering by latest first."""
        user_class = get_user_model()
        user1 = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        user2 = user_class.objects.create_user(
            username="user2", email="user2@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Admin")

        project_user1 = ProjectUser.objects.create(project=project, user=user1, role=role)
        project_user2 = ProjectUser.objects.create(project=project, user=user2, role=role)

        project_users = ProjectUser.objects.all()
        assert project_users[0] == project_user2
        assert project_users[1] == project_user1

    def test_relationships(self, user_f):
        """Verify bidirectional relationships between User/Project/ProjectUser."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Admin")

        project_user = ProjectUser.objects.create(project=project, user=user, role=role)

        assert project_user.project == project
        assert project_user.user == user
        assert project_user.role == role

        assert project_user in project.projectuser_set.all()
        assert project_user in user.projectuser_set.all()


@pytest.mark.django_db
class TestTaskModel:
    def test_task_creation(self, user_f):
        """Test basic task creation with required fields and default statuses."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )

        task = Task.objects.create(
            title="Test Task", description="This is a test task", project=project, created_by=user
        )

        assert task.title == "Test Task"
        assert task.description == "This is a test task"
        assert task.status == Task.STATUS_TO_DO
        assert task.priority == Task.PRIORITY_MEDIUM
        assert task.deadline is None
        assert task.project == project
        assert task.created_by == user
        assert isinstance(task.id, UUID)
        assert task.created_at is not None
        assert task.updated_at is not None
        assert task.created_at <= now()
        assert task.updated_at >= task.created_at

    def test_str_representation(self, user_f):
        """Check __str__ returns correct task identifier format."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )

        task = Task.objects.create(title="Test Task", project=project, created_by=user)
        assert str(task) == "Task: Test Task"

    def test_ordering(self, user_f):
        """Verify default queryset ordering by latest first."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )

        task1 = Task.objects.create(title="Task 1", project=project, created_by=user)
        task2 = Task.objects.create(title="Task 2", project=project, created_by=user)

        tasks = Task.objects.all()
        assert tasks[0] == task2
        assert tasks[1] == task1

    def test_updated_at_on_save(self, user_f):
        """Check updated_at field auto-updates on task modification."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )

        task = Task.objects.create(title="Test Task", project=project, created_by=user)
        initial_updated_at = task.updated_at

        task.title = "Updated Task"
        task.save()

        assert task.updated_at > initial_updated_at

    def test_performers_and_subscribers_relationships(self, user_f):
        """Verify task-performer and task-subscriber many-to-many relationships."""
        user_class = get_user_model()
        user1 = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        user2 = user_class.objects.create_user(
            username="user2", email="user2@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )

        task = Task.objects.create(title="Test Task", project=project, created_by=user1)

        TaskAssignment.objects.create(task=task, user=user1)
        TaskAssignment.objects.create(task=task, user=user2)
        assert task.performers.count() == 2
        assert user1 in task.performers.all()
        assert user2 in task.performers.all()

        TaskSubscription.objects.create(task=task, user=user1)
        TaskSubscription.objects.create(task=task, user=user2)
        assert task.subscribers.count() == 2
        assert user1 in task.subscribers.all()
        assert user2 in task.subscribers.all()

    def test_unique_constraints_in_task_assignment(self, user_f):
        """Test uniqueness constraint for task-performer assignments."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        TaskAssignment.objects.create(task=task, user=user)

        with pytest.raises(IntegrityError):
            TaskAssignment.objects.create(task=task, user=user)

    def test_unique_constraints_in_task_subscription(self, user_f):
        """Test uniqueness constraint for task-subscriber relationships."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        TaskSubscription.objects.create(task=task, user=user)

        with pytest.raises(IntegrityError):
            TaskSubscription.objects.create(task=task, user=user)


@pytest.mark.django_db
class TestTaskAssignmentModel:
    def test_task_assignment_creation(self, user_f):
        """Test creation of task-performer assignment with timestamp validation."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        assignment = TaskAssignment.objects.create(task=task, user=user)

        assert assignment.task == task
        assert assignment.user == user
        assert assignment.assigned_at is not None
        assert assignment.assigned_at <= now()

    def test_str_representation(self, user_f):
        """Check __str__ returns correct task-assignment identifier format."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        assignment = TaskAssignment.objects.create(task=task, user=user)
        assert str(assignment) == f"TaskAssignment: {task.title} - {user.username}"


@pytest.mark.django_db
class TestTaskSubscriptionModel:
    def test_task_subscription_creation(self, user_f):
        """Test creation of task-subscriber relationship with validity checks."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        subscription = TaskSubscription.objects.create(task=task, user=user)

        assert subscription.task == task
        assert subscription.user == user

    def test_str_representation(self, user_f):
        """Check __str__ returns correct task-subscription identifier format."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        subscription = TaskSubscription.objects.create(task=task, user=user)
        assert str(subscription) == f"TaskSubscription: of {user.username} to {task.title}"


@pytest.mark.django_db
class TestNotificationModel:
    def test_notification_creation(self, user_f):
        """Test basic notification creation with default status values."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        notification = Notification.objects.create(
            recipient=user, task=task, message="This is a test notification"
        )

        assert isinstance(notification.id, UUID)
        assert notification.recipient == user
        assert notification.task == task
        assert notification.message == "This is a test notification"
        assert notification.is_sent is False
        assert notification.sent_at is not None
        assert notification.sent_at <= now()

    def test_str_representation(self, user_f):
        """Check __str__ returns correct notification identifier format."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        notification = Notification.objects.create(
            recipient=user, task=task, message="This is a test notification"
        )
        expected_str = f"Notification: {task.title} - {user.username}"
        assert str(notification) == expected_str

    def test_ordering(self, user_f):
        """Verify default queryset ordering by latest first."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task1 = Task.objects.create(title="Task 1", project=project, created_by=user)
        task2 = Task.objects.create(title="Task 2", project=project, created_by=user)

        notification1 = Notification.objects.create(
            recipient=user, task=task1, message="First notification"
        )
        notification2 = Notification.objects.create(
            recipient=user, task=task2, message="Second notification"
        )

        notifications = Notification.objects.all()
        assert notifications[0] == notification2
        assert notifications[1] == notification1

    def test_default_is_sent(self, user_f):
        """Check is_sent field defaults to False on creation."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        notification = Notification.objects.create(
            recipient=user, task=task, message="Test notification"
        )
        assert notification.is_sent is False

    def test_relationships(self, user_f):
        """Verify bidirectional relationships between User/Task/Notification."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)

        notification = Notification.objects.create(
            recipient=user, task=task, message="Test notification"
        )

        assert notification.recipient == user
        assert notification.task == task

        assert notification in user.notifications.all()
        assert notification in task.task_notifications.all()


@pytest.mark.django_db
class TestInvitationModel:
    def test_invitation_creation(self, user_f):
        """Test invitation creation with all required fields and defaults."""
        user_class = get_user_model()
        invited_by = user_class.objects.create_user(
            username="inviter", email="inviter@example.com", password="12345"
        )
        invited_user = user_class.objects.create_user(
            username="invitee", email="invitee@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Member")

        invitation = Invitation.objects.create(
            project=project,
            invited_by=invited_by,
            invited_user=invited_user,
            role=role,
            token="test_token",
            expires_at=now() + timedelta(days=1),
        )

        assert isinstance(invitation.id, UUID)
        assert invitation.project == project
        assert invitation.invited_by == invited_by
        assert invitation.invited_user == invited_user
        assert invitation.role == role
        assert invitation.token == "test_token"
        assert invitation.expires_at is not None
        assert invitation.accepted is False
        assert invitation.created_at is not None
        assert invitation.created_at <= now()

    def test_str_representation(self, user_f):
        """Check __str__ returns detailed invitation information format."""
        user_class = get_user_model()
        invited_by = user_class.objects.create_user(
            username="inviter", email="inviter@example.com", password="12345"
        )
        invited_user = user_class.objects.create_user(
            username="invitee", email="invitee@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Member")

        invitation = Invitation.objects.create(
            project=project,
            invited_by=invited_by,
            invited_user=invited_user,
            role=role,
            token="test_token",
            expires_at=now() + timedelta(days=1),
        )
        expected_str = (
            f"Invitation: from {invited_by.username} to {invited_user.username} "
            f"on {project.name} as {role.name}"
        )
        assert str(invitation) == expected_str

    def test_ordering(self, user_f):
        """Verify default queryset ordering by latest first."""
        user_class = get_user_model()
        invited_by = user_class.objects.create_user(
            username="inviter", email="inviter@example.com", password="12345"
        )
        invited_user1 = user_class.objects.create_user(
            username="invitee1", email="invitee1@example.com", password="12345"
        )
        invited_user2 = user_class.objects.create_user(
            username="invitee2", email="invitee2@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Member")

        invitation1 = Invitation.objects.create(
            project=project,
            invited_by=invited_by,
            invited_user=invited_user1,
            role=role,
            token="token1",
            expires_at=now() + timedelta(days=1),
        )
        invitation2 = Invitation.objects.create(
            project=project,
            invited_by=invited_by,
            invited_user=invited_user2,
            role=role,
            token="token2",
            expires_at=now() + timedelta(days=1),
        )

        invitations = Invitation.objects.all()
        assert invitations[0] == invitation2
        assert invitations[1] == invitation1

    def test_default_accepted(self, user_f):
        """Check accepted field defaults to False on creation."""
        user_class = get_user_model()
        invited_by = user_class.objects.create_user(
            username="inviter", email="inviter@example.com", password="12345"
        )
        invited_user = user_class.objects.create_user(
            username="invitee", email="invitee@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Member")

        invitation = Invitation.objects.create(
            project=project,
            invited_by=invited_by,
            invited_user=invited_user,
            role=role,
            token="test_token",
            expires_at=now() + timedelta(days=1),
        )
        assert invitation.accepted is False

    def test_relationships(self, user_f):
        """Verify bidirectional relationships between Invitation/Project/Users."""
        user_class = get_user_model()
        invited_by = user_class.objects.create_user(
            username="inviter", email="inviter@example.com", password="12345"
        )
        invited_user = user_class.objects.create_user(
            username="invitee", email="invitee@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Member")

        invitation = Invitation.objects.create(
            project=project,
            invited_by=invited_by,
            invited_user=invited_user,
            role=role,
            token="test_token",
            expires_at=now() + timedelta(days=1),
        )

        assert invitation.project == project
        assert invitation.invited_by == invited_by
        assert invitation.invited_user == invited_user
        assert invitation.role == role

        assert invitation in project.invitations.all()
        assert invitation in invited_by.sent_invitations.all()
        assert invitation in invited_user.received_invitations.all()

    def test_expiration(self, user_f):
        """Verify invitation expiration timestamp validation logic."""
        user_class = get_user_model()
        invited_by = user_class.objects.create_user(
            username="inviter", email="inviter@example.com", password="12345"
        )
        invited_user = user_class.objects.create_user(
            username="invitee", email="invitee@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        role = Role.objects.create(name="Member")

        invitation = Invitation.objects.create(
            project=project,
            invited_by=invited_by,
            invited_user=invited_user,
            role=role,
            token="test_token",
            expires_at=now() - timedelta(days=1),
        )
        assert invitation.expires_at < now()


@pytest.mark.django_db
class TestAttachmentModel:
    def test_attachment_creation(self, user_f):
        """Test basic attachment creation with required fields validation."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)
        attachment = Attachment.objects.create(task=task, file_url="https://example.com/file.pdf")
        assert isinstance(attachment.id, UUID)
        assert attachment.task == task
        assert attachment.file_url == "https://example.com/file.pdf"

    def test_unique_constraint(self, user_f):
        """Verify uniqueness constraint for task-attachment relationships."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)
        Attachment.objects.create(task=task, file_url="https://example.com/file1.pdf")
        with pytest.raises(IntegrityError):
            Attachment.objects.create(task=task, file_url="https://example.com/file2.pdf")

    def test_required_fields(self):
        """Test mandatory fields validation during attachment creation."""
        with pytest.raises(IntegrityError):
            Attachment.objects.create()

    def test_str_representation(self, user_f):
        """Check __str__ returns correct attachment identifier format."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)
        attachment = Attachment.objects.create(task=task, file_url="https://example.com/file.pdf")
        assert str(attachment) == "Attachment: to Test Task"

    def test_related_name(self, user_f):
        """Verify related_name configuration for task-attachment relationship."""
        user_class = get_user_model()
        user = user_class.objects.create_user(
            username="user1", email="user1@example.com", password="12345"
        )
        project = Project.objects.create(
            name="Test Project",
            created_by=user_f,
        )
        task = Task.objects.create(title="Test Task", project=project, created_by=user)
        attachment = Attachment.objects.create(task=task, file_url="https://example.com/file.pdf")
        assert task.attachment == attachment


@pytest.mark.django_db
class TestRoleModel:
    def test_role_creation(self):
        """Test basic role creation with empty permissions set."""
        role = Role.objects.create(name="Admin")
        assert isinstance(role.id, UUID)
        assert role.name == "Admin"
        assert role.permissions.count() == 0

    def test_unique_name_constraint(self):
        """Verify role name uniqueness constraint enforcement."""
        Role.objects.create(name="Admin")
        with pytest.raises(IntegrityError):
            Role.objects.create(name="Admin")

    def test_permissions_relationship(self):
        """Test adding/removing permissions to role via through model."""
        role = Role.objects.create(name="Editor")
        permission1 = Permission.objects.get(action=Permission.READ, target_model="task")
        permission2 = Permission.objects.get(action=Permission.UPDATE, target_model="project")
        RolePermission.objects.create(role=role, permission=permission1)
        RolePermission.objects.create(role=role, permission=permission2)
        assert role.permissions.count() == 2
        assert permission1 in role.permissions.all()
        assert permission2 in role.permissions.all()

    def test_str_representation(self):
        """Check __str__ returns correct role identifier format."""
        role = Role.objects.create(name="Viewer")
        assert str(role) == "Role: Viewer"

    def test_related_name(self):
        """Verify related_name configuration for role-permission relationship."""
        role = Role.objects.create(name="Manager")
        permission = Permission.objects.get(action=Permission.CREATE, target_model="user")
        RolePermission.objects.create(role=role, permission=permission)
        assert role in permission.roles.all()

    def test_empty_permissions(self):
        """Test role behavior when no permissions are assigned."""
        role = Role.objects.create(name="Guest")
        assert role.permissions.count() == 0
        assert not list(role.permissions.all())

    def test_remove_permission(self):
        """Verify permission removal from role via through model deletion."""
        role = Role.objects.create(name="Moderator")
        permission = Permission.objects.create(action=Permission.DELETE, target_model="comment")
        rp = RolePermission.objects.create(role=role, permission=permission)
        assert role.permissions.count() == 1
        rp.delete()
        assert role.permissions.count() == 0


@pytest.mark.django_db
class TestPermissionModel:
    def test_validation_errors(self):
        """Test field validation for permission model constraints."""
        with pytest.raises(ValidationError) as e:
            permission = Permission(action=Permission.EDIT_FIELD, target_model="task")
            permission.clean()
        assert "Field name must be specified" in str(e.value)

        with pytest.raises(ValidationError) as e:
            permission = Permission(
                action=Permission.DELETE, target_model="project", field_name="description"
            )
            permission.clean()
        assert "Field name must not be specified" in str(e.value)

    def test_str_representation(self):
        """Check __str__ returns correct permission identifier format."""
        permission1 = Permission.objects.get(action=Permission.UPDATE, target_model="task")
        permission2 = Permission.objects.get(
            action=Permission.EDIT_FIELD, target_model="project", field_name="name"
        )
        assert str(permission1) == "Permission: Update task"
        assert str(permission2) == "Permission: Edit Field project name"

    def test_save_method_calls_clean(self):
        """Verify save() method triggers full_clean() validation."""
        with pytest.raises(ValidationError):
            Permission.objects.create(action=Permission.NULLIFY_FIELD, target_model="user")


@pytest.mark.django_db
class TestRolePermissionModel:
    def test_role_permission_creation(self):
        """Test creation of role-permission relationship via through model."""
        role = Role.objects.create(name="Editor")
        permission = Permission.objects.get(action=Permission.UPDATE, target_model="task")
        rp = RolePermission.objects.create(role=role, permission=permission)
        assert isinstance(rp.id, UUID)
        assert rp.role == role
        assert rp.permission == permission

    def test_unique_constraint(self):
        """Verify uniqueness constraint for role-permission assignments."""
        role = Role.objects.create(name="Admin")
        permission = Permission.objects.get(action=Permission.CREATE, target_model="project")
        RolePermission.objects.create(role=role, permission=permission)
        with pytest.raises(IntegrityError):
            RolePermission.objects.create(role=role, permission=permission)

    def test_str_representation(self):
        """Check __str__ returns correct role-permission identifier format."""
        role = Role.objects.create(name="Viewer")
        permission = Permission.objects.get(action=Permission.READ, target_model="task")
        rp = RolePermission.objects.create(role=role, permission=permission)
        assert str(rp) == f"RolePermission: {role.name} - {permission}"

    def test_related_name(self):
        """Verify related_name configuration for role-permission relationship."""
        role = Role.objects.create(name="Manager")
        permission1 = Permission.objects.get(action=Permission.CREATE, target_model="user")
        permission2 = Permission.objects.get(action=Permission.DELETE, target_model="user")
        rp1 = RolePermission.objects.create(role=role, permission=permission1)
        rp2 = RolePermission.objects.create(role=role, permission=permission2)
        assert rp1 in role.permissions.through.objects.filter(role=role)
        assert rp2 in role.permissions.through.objects.filter(role=role)
        assert permission1 in role.permissions.all()
        assert permission2 in role.permissions.all()

    def test_cascade_delete(self):
        """Test cascade deletion behavior for role-permission relationships."""
        role = Role.objects.create(name="Tester")
        permission = Permission.objects.get(action=Permission.READ, target_model="task")
        rp = RolePermission.objects.create(role=role, permission=permission)
        role.delete()
        assert not RolePermission.objects.filter(id=rp.id).exists()

        role = Role.objects.create(name="Reviewer")
        permission = Permission.objects.get(action=Permission.UPDATE, target_model="task")
        rp = RolePermission.objects.create(role=role, permission=permission)

        permission.delete()
        assert not RolePermission.objects.filter(id=rp.id).exists()

    def test_required_fields(self):
        """Test mandatory fields validation during role-permission creation."""
        with pytest.raises(IntegrityError):
            RolePermission.objects.create()
