from django.urls import include, path
from rest_framework import routers

from .views import PermissionViewSet, ProjectViewSet, RoleViewSet, TaskViewSet

router = routers.DefaultRouter()
router.register(r"projects/v1", ProjectViewSet, basename="project")
router.register(r"tasks/v1", TaskViewSet, basename="task")
router.register(r"roles/v1", RoleViewSet, basename="role")
router.register(r"permissions/v1", PermissionViewSet, basename="permission")

urlpatterns = [
    path("", include(router.urls)),
]
