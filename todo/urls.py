from django.urls import include, path
from rest_framework import routers

from .views import ProjectViewSet, TaskViewSet

router = routers.DefaultRouter()
router.register(r"projects/v1", ProjectViewSet, basename="project")
router.register(r"tasks/v1", TaskViewSet, basename="task")

urlpatterns = [
    path("", include(router.urls)),
]
