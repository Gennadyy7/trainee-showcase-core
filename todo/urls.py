from django.urls import include, path
from rest_framework import routers

from .views import (
    AuthorizationAPIView,
    InvitationViewSet,
    PermissionViewSet,
    ProjectUserViewSet,
    ProjectViewSet,
    RefreshAPIView,
    ResendVerificationAPIView,
    ResetAPIView,
    ResetConfirmAPIView,
    RoleViewSet,
    TaskViewSet,
    TokenVerificationAPIView,
    UserRegistrationViewSet,
    UserViewSet,
)

router = routers.DefaultRouter()
router.register(r"projects", ProjectViewSet, basename="project")
router.register(r"tasks", TaskViewSet, basename="task")
router.register(r"roles", RoleViewSet, basename="role")
router.register(r"permissions", PermissionViewSet, basename="permission")
router.register(r"projectusers", ProjectUserViewSet, basename="projectuser")
router.register(r"user_registration", UserRegistrationViewSet, basename="user_registration")
router.register(r"invitations", InvitationViewSet, basename="invitation")
router.register(r"users", UserViewSet, basename="user")

urlpatterns = [
    path("", include(router.urls)),
    path("verify/<uuid:token>/", TokenVerificationAPIView.as_view(), name="verify-token"),
    path("login/", AuthorizationAPIView.as_view(), name="login-user"),
    path("refresh/", RefreshAPIView.as_view(), name="refresh-token"),
    path("reset-password/", ResetAPIView.as_view(), name="reset-password"),
    path(
        "reset-password/confirm/<uuid:token>/",
        ResetConfirmAPIView.as_view(),
        name="reset-password-confirm",
    ),
    path("resend-verification/", ResendVerificationAPIView.as_view(), name="resend-verification"),
    # path("me/", GetMeAPIView.as_view(), name="me"),
    # path('test_task/', test, name='test_task'),
]
