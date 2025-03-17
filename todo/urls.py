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
router.register(r"projects/v1", ProjectViewSet, basename="project")
router.register(r"tasks/v1", TaskViewSet, basename="task")
router.register(r"roles/v1", RoleViewSet, basename="role")
router.register(r"permissions/v1", PermissionViewSet, basename="permission")
router.register(r"projectusers/v1", ProjectUserViewSet, basename="projectuser")
router.register(r"users/v1", UserViewSet, basename="user")
router.register(r"invitations/v1", InvitationViewSet, basename="invitation")

urlpatterns = [
    path("", include(router.urls)),
    # path('test_task/', test, name='test_task'),
]
