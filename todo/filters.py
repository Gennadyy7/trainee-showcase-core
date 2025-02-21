from rest_framework import filters


class TaskTitleFilterBackend(filters.BaseFilterBackend):
    def filter_queryset(self, request, queryset, _view):
        """
        Filters the queryset based on the 'title' query parameter.

        Args:
            request (HttpRequest): The incoming HTTP request.
            queryset (QuerySet): The initial queryset to be filtered.
            _view (APIView): The view instance (unused).

        Returns:
            QuerySet: The filtered queryset.
        """
        title = request.query_params.get("title")
        if title:
            queryset = queryset.filter(title__icontains=title)
        return queryset


class TaskStatusFilterBackend(filters.BaseFilterBackend):
    def filter_queryset(self, request, queryset, _view):
        """
        Filters the queryset based on the 'status' query parameter.

        Args:
            request (HttpRequest): The incoming HTTP request.
            queryset (QuerySet): The initial queryset to be filtered.
            _view (APIView): The view instance (unused).

        Returns:
            QuerySet: The filtered queryset.
        """
        status = request.query_params.get("status")
        if status:
            queryset = queryset.filter(status=status)
        return queryset
