from django.urls import path
from auth_users.views import (
    CookieTokenObtainPairView, LogoutView, CookieTokenRefreshView,
    RegisterView, RoleViewSet, PermissionViewSet, UsersViewSet
)
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r'roles', RoleViewSet, basename='role')
router.register(r'permissions', PermissionViewSet, basename='permission')
router.register(r'users', UsersViewSet, basename='user')

urlpatterns = [
    path("login/", CookieTokenObtainPairView.as_view(), name="auth-login"),
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("refresh/", CookieTokenRefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
] + router.urls
