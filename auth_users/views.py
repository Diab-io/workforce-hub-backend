from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework.response import Response
from rest_framework import status, viewsets
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.decorators import action
from auth_users.serializers import RegisterSerializer, RoleSerializer, PermissionSerializer, UsersSerializer
from auth_users.permissions import PermissionRequiredMixin
from auth_users.models import Role, Permission, UserRole
from employee_management.serializers import EmployeeSummarySerializer
from employee_management.models import Employee


User = get_user_model()


REFRESH_COOKIE_NAME = getattr(settings, "REFRESH_COOKIE_NAME", "refresh_token")
REFRESH_COOKIE_SECURE = getattr(settings, "REFRESH_COOKIE_SECURE", True)
REFRESH_COOKIE_SAMESITE = getattr(settings, "REFRESH_COOKIE_SAMESITE", "Lax")
REFRESH_COOKIE_HTTPONLY = True
REFRESH_COOKIE_MAX_AGE = getattr(settings, "REFRESH_COOKIE_MAX_AGE", None)

class CookieTokenObtainPairView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        data = getattr(response, "data", {})

        refresh = data.get("refresh")
        if refresh:
            response.set_cookie(
                REFRESH_COOKIE_NAME,
                refresh,
                max_age=REFRESH_COOKIE_MAX_AGE,
                httponly=REFRESH_COOKIE_HTTPONLY,
                secure=REFRESH_COOKIE_SECURE,
                samesite=REFRESH_COOKIE_SAMESITE,
            )
            response.data.pop("refresh", None)

        access_token = response.data.get('access')
        if access_token:
            token = AccessToken(access_token)
            user_id = token.payload.get('user_id')
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return response
            try:
                employee = user.employee_profile
            except Employee.DoesNotExist:
                employee = None

            if employee is not None:
                employee_serializer = EmployeeSummarySerializer(employee)
                response.data["employee"] = employee_serializer.data
            else:
                response.data["employee"] = None

            response.data["roles"] = [
                user_role.role.name
                for user_role in user.roles.select_related("role")
            ]

            response.data["permissions"] = user.get_permissions()

        return response

class CookieTokenRefreshView(APIView):
    """
    Refresh endpoint that reads refresh token from cookie when not provided in request data.
    Returns a new access token, and if SIMPLE_JWT rotates refresh tokens, updates cookie.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, *args, **kwargs):
        refresh_token = request.data.get("refresh") or request.COOKIES.get(REFRESH_COOKIE_NAME)
        if not refresh_token:
            return Response({"detail": "Refresh token not provided."}, status=status.HTTP_401_UNAUTHORIZED)

        serializer = TokenRefreshSerializer(data={"refresh": refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)

        tokens = serializer.validated_data
        response = Response(tokens, status=status.HTTP_200_OK)

        new_refresh = tokens.get("refresh")
        if new_refresh:
            response.set_cookie(
                REFRESH_COOKIE_NAME,
                new_refresh,
                max_age=REFRESH_COOKIE_MAX_AGE,
                httponly=REFRESH_COOKIE_HTTPONLY,
                secure=REFRESH_COOKIE_SECURE,
                samesite=REFRESH_COOKIE_SAMESITE,
            )
            response.data.pop("refresh", None)

        return response


class RegisterView(GenericAPIView):
    """
    Register a new user, set the refresh token in an HttpOnly cookie and
    return an access token in the response body.
    """
    serializer_class = RegisterSerializer
    permission_classes = (AllowAny,)

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        data = {
            "access": access_token,
            "user": serializer.data
        }
        response = Response(data, status=status.HTTP_201_CREATED)

        response.set_cookie(
            REFRESH_COOKIE_NAME,
            refresh_token,
            max_age=REFRESH_COOKIE_MAX_AGE,
            httponly=REFRESH_COOKIE_HTTPONLY,
            secure=REFRESH_COOKIE_SECURE,
            samesite=REFRESH_COOKIE_SAMESITE,
        )

        return response


class LogoutView(APIView):
    """
    Clear refresh cookie on logout. If you use token blacklisting you should also blacklist the refresh token.
    """
    def post(self, request, *args, **kwargs):
        response = Response({"detail": "Logged out"}, status=status.HTTP_200_OK)
        response.delete_cookie(REFRESH_COOKIE_NAME)
        return response


class RoleViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer

    permission_required = {
        'list': 'role.view',
        'retrieve': 'role.view',
        'create': 'role.create',
        'update': 'role.update',
        'partial_update': 'role.update',
        'destroy': 'role.delete',
        'add_user': 'role.update',
        'list_users':'role.view',
        'remove_user': 'role.update'
    }

    @action(detail=True, methods=['post'], url_path='add-user')
    @transaction.atomic
    def add_user(self, request, pk=None):
        """
            POST /roles/{pk}/add-user/
            Body JSON: { "user_id": <int> }
            Idempotent: if mapping exists, returns 200 with role data.
        """
        role = self.get_object()
        user_id = request.data.get('user_id')
        if not user_id:
            return Response({"detail": "User ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        user = get_object_or_404(User, pk=user_id)

        obj, created = UserRole.objects.get_or_create(user=user, role=role)
        if created:
            status_code = status.HTTP_201_CREATED
        else:
            status_code = status.HTTP_200_OK
        
        serializer = self.get_serializer(role)
        return Response(serializer.data, status=status_code)

    @action(detail=True, methods=['post'], url_path='remove-user')
    @transaction.atomic
    def remove_user(self, request, pk=None):
        """
            POST /roles/{pk}/remove-user/
            Body JSON: { "user_id": <int> }
            If mapping doesn't exist, returns 204 No Content (idempotent).
        """
        role = self.get_object()
        user_id = request.data.get('user_id')
        if not user_id:
            return Response({"detail": "User ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        user = get_object_or_404(User, pk=user_id)
        deleted, _ = UserRole.objects.filter(user=user, role=role).delete()
        if deleted:
            return Response(status=status.HTTP_204_NO_CONTENT)
        else:
            return Response(status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'], url_path='users')
    def list_users(self, request, pk=None):
        """
            GET /roles/{pk}/users/
            Returns list of users in this role.
        """
        role = self.get_object()
        users_qs = User.objects.filter(roles__role=role).distinct()
        serializer = RegisterSerializer(users_qs, many=True)
        return Response(serializer.data)


class UsersViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UsersSerializer

    @action(detail=True, methods=['post'], url_path="archive-user")
    @transaction.atomic
    def archive_user(self, request, pk=None):
        """
            POST /users/{pk}/archive-user/
        """
        user = self.get_object()

        if not user.is_active:
            return Response(status=status.HTTP_204_NO_CONTENT)
        
        updated = User.objects.filter(pk=user.pk, is_active=True).update(is_active=False)
        if updated:
            return Response(status=status.HTTP_204_NO_CONTENT)
        
        return Response({'detail': 'Could not archive user'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


    @action(detail=True, methods=['post'], url_path="unarchive-user")
    @transaction.atomic
    def unarchive_user(self, request, pk=None):
        """
            POST /users/{pk}/unarchive-user/
        """
        user = self.get_object()
        
        if user.is_active:
            return Response(status=status.HTTP_204_NO_CONTENT)
        
        updated = User.objects.filter(pk=user.pk, is_active=True).update(is_active=True)
        if updated:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response({'detail': 'Could not archive user'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    

    @action(detail=True, methods=['post'], url_path="create-employee")
    @transaction.atomic
    def create_employee(self, request, pk=None):
        """
        POST /users/{pk}/create-employee/
        Creates an employee record linked to this user.
        """
        user = self.get_object()
        
        if hasattr(user, 'employee_profile'):
            return Response(
                {'detail': 'Employee already exists for this user'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        
        employee = Employee.objects.create(
            user=user,
            name=f"{user.first_name} {user.last_name}".strip(),
            email=user.email,
        )
        
        return Response({
            'id': employee.id,
            'name': employee.name,
            'email': employee.email,
        }, status=status.HTTP_201_CREATED)




class PermissionViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_required = 'permission.manage'
