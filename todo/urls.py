from django.urls import include, path
from rest_framework import routers

from .views import (
    PermissionViewSet,
    ProjectUserViewSet,
    ProjectViewSet,
    RoleViewSet,
    TaskViewSet,
    UserViewSet,
)

router = routers.DefaultRouter()
router.register(r"projects", ProjectViewSet, basename="project")
router.register(r"tasks", TaskViewSet, basename="task")
router.register(r"roles", RoleViewSet, basename="role")
router.register(r"permissions", PermissionViewSet, basename="permission")
router.register(r"projectusers", ProjectUserViewSet, basename="projectuser")
router.register(r"users", UserViewSet, basename="user")

urlpatterns = [
    path("", include(router.urls)),
]
