from unittest.mock import Mock, call

from django.test import TestCase

from todo.filters import TaskFilterBackend


class TaskCombinedFilterBackendTestCase(TestCase):
    def setUp(self):
        self.filter_backend = TaskFilterBackend()

        self.queryset = Mock()
        self.queryset.filter.return_value = self.queryset
        self.view = Mock()

    def test_filter_queryset_with_title_only(self):
        """Test combined filtering by title and status."""
        request = Mock()
        request.query_params.get.side_effect = {
            "title": "test",
        }.get

        result = self.filter_backend.filter_queryset(request, self.queryset, self.view)

        self.queryset.filter.assert_called_once_with(title__icontains="test")

        self.assertEqual(result, self.queryset.filter.return_value)

    def test_filter_queryset_with_status_only(self):
        """Test filtering by status only."""
        request = Mock()
        request.query_params.get.side_effect = {
            "status": "completed",
        }.get

        result = self.filter_backend.filter_queryset(request, self.queryset, self.view)

        self.queryset.filter.assert_called_once_with(status="completed")

        self.assertEqual(result, self.queryset.filter.return_value)

    def test_filter_queryset_with_title_and_status(self):
        """Test combined filtering by title and status."""
        request = Mock()
        request.query_params.get.side_effect = {"title": "test", "status": "completed"}.get

        result = self.filter_backend.filter_queryset(request, self.queryset, self.view)

        self.queryset.filter.assert_has_calls(
            [call(title__icontains="test"), call(status="completed")]
        )
        self.assertEqual(result, self.queryset.filter.return_value)

    def test_filter_queryset_with_no_params(self):
        """Test no filtering when no parameters are provided."""
        request = Mock()
        request.query_params.get.return_value = None

        result = self.filter_backend.filter_queryset(request, self.queryset, self.view)

        self.queryset.filter.assert_not_called()
        self.assertEqual(result, self.queryset)
