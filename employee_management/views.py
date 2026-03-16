from rest_framework import viewsets, status, filters
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from employee_management.models import (
    Employee, EmployeeOnboarding, EmployeeOnboardingChecklist,
    AssetAssignment, Asset, Department
)
from employee_management.serializers import (
    FullEmployeeSerializer, EmployeeOnboardingChecklistSerializer, EmployeeOnboardingSerializer,
    AssetAssignmentCreateSerializer, AssetAssignmentUpdateSerializer, AssetSerializer, DepartmentSerializer
)
from django.utils import timezone
from django.db.models import Count
from auth_users.permissions import PermissionRequiredMixin
from employee_management.filters import EmployeeFilter

# Create your views here.
class DepartmentViewset(PermissionRequiredMixin, viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_required = {
        'list': 'department.view',
        'retrieve': 'department.view',
        'create': 'department.create',
        'update': 'department.update',
        'partial_update': 'department.update',
        'destroy': 'department.delete',
        'employees': 'department.view',
    }

    def get_queryset(self):
        return Department.objects.select_related("manager").annotate(employee_count=Count("employees"))
    
    @action(detail=True, methods=['get'])
    def employees(self, request, pk=None):
        """Get all employees in a department."""
        department = self.get_object()
        employees = department.employees.filter(is_active=True)
        serializer = FullEmployeeSerializer(employees, many=True)
        return Response(serializer.data)


class EmployeeViewset(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = Employee.objects.select_related('user', 'department', 'line_manager')
    serializer_class = FullEmployeeSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    permission_required = {
        'list': 'employee.view',
        'retrieve': 'employee.view',
        'create': 'employee.create',
        'update': 'employee.update',
        'partial_update': 'employee.update',
        'destroy': 'employee.delete',
        'offboard': 'employee.offboard',
        'reactivate': 'employee.reactivate',
        'me': 'default',
        'direct_reports': 'employee.view'
    }
    filterset_class = EmployeeFilter

    @action(detail=False, methods=['get'])
    def me(self, request):
        """Get current user's employee profile."""
        try:
            employee = request.user.employee_profile
            serializer = FullEmployeeSerializer(employee)
            return Response(serializer.data)
        except Employee.DoesNotExist:
            return Response(
                {'detail': 'Employee profile not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

    @action(detail=True, methods=['get'])
    def direct_reports(self, request, pk=None):
        """Get direct reports of an employee."""
        employee = self.get_object()
        reports = employee.direct_reports.filter(is_active=True)
        serializer = FullEmployeeSerializer(reports, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def offboard(self, request, pk=None):
        employee = self.get_object()

        active_assignments = employee.asset_assignments.filter(returned_on__isnull=True)

        today = timezone.now().date()
        active_assignments.update(returned_on=today)

        assets = [assignment.asset for assignment in active_assignments]

        employee.is_active = False
        employee.save()

        if employee.user:
            employee.user.is_active = False
            employee.user.save()

        asset_data = AssetSerializer(assets, many=True).data

        return Response({
            "message": f"Employee {employee.name} offboarded successfully.",
            "assets_returned": asset_data
        })        
    
    @action(detail=True, methods=['post'])
    def reactivate(self, request, pk=None):
        employee = self.get_object()

        employee.is_active = True
        employee.save()

        if employee.user:
            employee.user.is_active = True
            employee.user.save()

        return Response({
            "message": f"Employee {employee.name} reactivated successfully."
        })



class EmployeeOnboardingViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = EmployeeOnboarding.objects.all()
    serializer_class = EmployeeOnboardingSerializer
    permission_required = {
        'list': 'employee.view',
        'retrieve': 'employee.view',
        'create': 'employee.create',
        'update': 'employee.update',
        'partial_update': 'employee.update',
        'destroy': 'employee.delete',
        'mark_complete': 'employee.update',
    }


class EmployeeOnboardingChecklistViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = EmployeeOnboardingChecklist.objects.all()
    serializer_class = EmployeeOnboardingChecklistSerializer
    permission_required = {
        'list': 'employee.view',
        'retrieve': 'employee.view',
        'create': 'employee.create',
        'update': 'employee.update',
        'partial_update': 'employee.update',
        'destroy': 'employee.delete',
        'mark_complete': 'employee.update',
    }

    @action(detail=True, methods=['post'], url_path="mark-complete")
    def mark_complete(self, request, pk=None):
        checklist = self.get_object()
        if request.user != checklist.responsible.user:
            return Response({"detail": "Only the user responsible can mark as complete"}, status=status.HTTP_401_UNAUTHORIZED)
        checklist.completed = True
        checklist.save()
        return Response({"detail": "Checklist completed"})



class AssetAssignmentViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = AssetAssignment.objects.all()
    permission_required = {
        'list': 'asset.view',
        'retrieve': 'asset.view',
        'create': 'asset.create',
        'update': 'asset.update',
        'partial_update': 'asset.update',
        'destroy': 'asset.delete',
        'mark_complete': 'asset.update',
    }

    def get_serializer_class(self):
        if self.action == 'create':
            return AssetAssignmentCreateSerializer
        return AssetAssignmentUpdateSerializer


class AssetViewset(PermissionRequiredMixin, viewsets.ModelViewSet):
    queryset = Asset.objects.all()
    serializer_class = AssetSerializer
    permission_required = {
        'list': 'asset.view',
        'retrieve': 'asset.view',
        'create': 'asset.create',
        'update': 'asset.update',
        'partial_update': 'asset.update',
        'destroy': 'asset.delete',
        'mark_complete': 'asset.update',
    }

