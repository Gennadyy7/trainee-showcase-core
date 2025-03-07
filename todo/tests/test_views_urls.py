from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.reverse import reverse_lazy
from rest_framework.test import APIClient, APITestCase

from todo.models import Permission, Project, ProjectUser, Role, Task


class ViewsAndUrlsTestCase(APITestCase):
    def setUp(self):
        # Создаем клиент для тестирования API
        self.client = APIClient()

        user_class = get_user_model()

        # Создаем тестовых пользователей
        self.superuser = user_class.objects.create_superuser(
            username="superuser", password="password", email="mail123@gmail.com"
        )
        self.regular_user = user_class.objects.create_user(
            username="regular", password="password", email="mail222@gmail.com"
        )

        # Создаем тестовый проект
        self.project = Project.objects.create(name="Test Project")

        # Создаем тестовую задачу
        self.task = Task.objects.create(
            title="Test Task",
            description="Test Description",
            project=self.project,
            created_by=self.regular_user,
        )

        # Создаем роль и права доступа
        self.role = Role.objects.create(name="Editor")
        self.permission = Permission.objects.get(action=Permission.UPDATE, target_model="task")
        self.role.permissions.add(self.permission)

        # Связываем пользователя с проектом
        self.project_user = ProjectUser.objects.create(
            project=self.project, user=self.regular_user, role=self.role
        )

    def test_project_list_url(self):
        """Тест: Доступность списка проектов"""
        self.client.force_authenticate(user=self.regular_user)
        url = reverse_lazy("project-list")  # Генерация URL через имя маршрута
        response = self.client.get(url)
        print("привет", response)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_task_list_url(self):
        """Тест: Доступность списка задач"""
        self.client.force_authenticate(user=self.regular_user)
        url = reverse_lazy("task-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_project_create_as_superuser(self):
        """Тест: Создание проекта суперпользователем"""
        self.client.force_authenticate(user=self.superuser)
        url = reverse_lazy("project-list")
        data = {"name": "New Project"}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Project.objects.filter(name="New Project").exists())

    def test_project_create_as_regular_user(self):
        """Тест: Создание проекта обычным пользователем"""
        self.client.force_authenticate(user=self.regular_user)
        url = reverse_lazy("project-list")
        data = {"name": "New Project"}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_task_create_as_regular_user(self):
        """Тест: Создание задачи обычным пользователем"""
        self.client.force_authenticate(user=self.regular_user)
        url = reverse_lazy("task-list")
        data = {"title": "New Task", "description": "New Description", "project": self.project.id}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_user_detail_as_self(self):
        """Тест: Получение информации о собственном пользователе"""
        self.client.force_authenticate(user=self.regular_user)
        url = reverse_lazy("user-detail", kwargs={"pk": self.regular_user.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_user_detail_as_other(self):
        """Тест: Получение информации о чужом пользователе"""
        user_class = get_user_model()
        other_user = user_class.objects.create_user(username="other", password="password")
        self.client.force_authenticate(user=self.regular_user)
        url = reverse_lazy("user-detail", kwargs={"pk": other_user.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
