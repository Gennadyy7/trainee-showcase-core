from django.urls import include, path
from rest_framework import routers

from .views import (
    InvitationViewSet,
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
router.register(r"invitations", InvitationViewSet, basename="invitation")

urlpatterns = [
    path("", include(router.urls)),
    # path('test_task/', test, name='test_task'),
]
