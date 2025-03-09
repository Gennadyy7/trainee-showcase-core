from unittest.mock import Mock

from django.test import TestCase

from todo.filters import TaskStatusFilterBackend, TaskTitleFilterBackend


class TaskTitleFilterBackendTestCase(TestCase):
    def setUp(self):
        self.filter_backend = TaskTitleFilterBackend()

        self.queryset = Mock()

        self.view = Mock()

    def test_filter_queryset_with_title(self):
        """Test title filter applies case-insensitive contains lookup."""

        request = Mock()
        request.query_params.get.return_value = "test"

        result = self.filter_backend.filter_queryset(request, self.queryset, self.view)

        self.queryset.filter.assert_called_once_with(title__icontains="test")

        self.assertEqual(result, self.queryset.filter.return_value)


class TaskStatusFilterBackendTestCase(TestCase):
    def setUp(self):
        self.filter_backend = TaskStatusFilterBackend()

        self.queryset = Mock()

        self.view = Mock()

    def test_filter_queryset_with_status(self):
        """Test status filter applies exact match lookup."""
        request = Mock()
        request.query_params.get.return_value = "completed"

        result = self.filter_backend.filter_queryset(request, self.queryset, self.view)

        self.queryset.filter.assert_called_once_with(status="completed")

        self.assertEqual(result, self.queryset.filter.return_value)
