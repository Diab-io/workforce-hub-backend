from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Count
from django.utils import timezone
from employee_management.models import Department, Employee
from .models import (
    TimeOffType,
    LeaveAllocation,
    LeaveRequest,
    LeaveRequestLog
)
from .serializers import (
    TimeOffTypeSerializer,
    LeaveAllocationSerializer,
    BulkAllocationSerializer,
    LeaveRequestSerializer,
    LeaveRequestListSerializer,
    LeaveRequestActionSerializer,
    LeaveRequestLogSerializer,
    EmployeeLeaveBalanceSerializer,
    DepartmentSerializer
)
from auth_users.permissions import PermissionRequiredMixin
from .permissions import (
    IsOwnerOrHROrManager,
    CanApproveAsManager,
    CanApproveAsHR,
    user_has_permission
)
from .services import (
    LeaveCalculationService,
    AllocationService,
    LeaveRequestService,
    ReportService
)
from employee_management.views import EmployeeViewset


class EmployeeViewSet(EmployeeViewset):
    permission_required = {
        **EmployeeViewset.permission_required,
        'leave_balance': 'employee.view',
    }

    @action(detail=True, methods=['get'])
    def leave_balance(self, request, pk=None):
        """Get leave balance summary for an employee."""
        employee = self.get_object()
        year = request.query_params.get('year', timezone.now().year)
        
        time_off_types = TimeOffType.objects.filter(is_active=True)
        balance_data = []
        
        for ttype in time_off_types:
            balance = LeaveCalculationService.get_employee_balance(
                employee=employee,
                time_off_type=ttype,
                year=int(year)
            )
            if balance['total'] > 0:  # Only include if allocation exists
                balance_data.append({
                    'time_off_type': TimeOffTypeSerializer(ttype).data,
                    'allocated_days': balance['allocated'],
                    'carried_forward_days': balance['carried_forward'],
                    'total_days': balance['total'],
                    'used_days': balance['used'],
                    'pending_days': balance['pending'],
                    'available_days': balance['available']
                })

        serializer = EmployeeLeaveBalanceSerializer(balance_data, many=True)
        return Response(serializer.data)


class TimeOffTypeViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    """ViewSet for TimeOffType management."""
    queryset = TimeOffType.objects.all()
    serializer_class = TimeOffTypeSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'code']
    ordering_fields = ['name', 'default_days']
    ordering = ['name']
    
    permission_required = {
        'list': 'timeofftype.view',
        'retrieve': 'timeofftype.view',
        'create': 'timeofftype.create',
        'update': 'timeofftype.update',
        'partial_update': 'timeofftype.update',
        'destroy': 'timeofftype.delete',
    }

    def get_queryset(self):
        queryset = super().get_queryset()
        # Filter active only unless user has HR permissions
        if not user_has_permission(self.request.user, 'timeofftype.create'):
            queryset = queryset.filter(is_active=True)
        return queryset


class LeaveAllocationViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    """ViewSet for LeaveAllocation management."""
    queryset = LeaveAllocation.objects.select_related(
        'employee', 'employee__user', 'time_off_type', 'allocated_by'
    )
    serializer_class = LeaveAllocationSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['employee', 'time_off_type', 'year']
    ordering_fields = ['year', 'created_at']
    ordering = ['-year', 'employee']
    
    permission_required = {
        'list': 'allocation.view',
        'retrieve': 'allocation.view',
        'create': 'allocation.create',
        'update': 'allocation.update',
        'partial_update': 'allocation.update',
        'destroy': 'allocation.delete',
        'bulk_allocate': 'allocation.bulk',
        'my_allocations': 'default',  # Any authenticated user can view their own
    }

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        
        try:
            employee = user.employee_profile
        except Employee.DoesNotExist:
            return queryset.none()

        # Users with view_all permission see everything
        if user_has_permission(user, 'leave.view_all'):
            return queryset

        # Users with manager permission see their direct reports
        if user_has_permission(user, 'leave.approve_manager'):
            return queryset.filter(
                Q(employee=employee) |
                Q(employee__line_manager=employee)
            )

        # Regular employees see only their own
        return queryset.filter(employee=employee)

    def perform_create(self, serializer):
        serializer.save(allocated_by=self.request.user.employee_profile)

    @action(detail=False, methods=['post'])
    def bulk_allocate(self, request):
        """
        Bulk allocate leave to multiple employees.
        Can target by employee IDs, department IDs, or all active employees.
        """
        serializer = BulkAllocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        result = serializer.create_allocations(
            allocated_by=request.user.employee_profile
        )
        
        return Response({
            'message': 'Bulk allocation completed.',
            'created': result['created_count'],
            'updated': result['updated_count'],
            'errors': result['error_count'],
            'error_details': result['errors']
        }, status=status.HTTP_200_OK if not result['errors'] else status.HTTP_207_MULTI_STATUS)

    @action(detail=False, methods=['get'])
    def my_allocations(self, request):
        """Get current user's leave allocations."""
        year = request.query_params.get('year', timezone.now().year)
        allocations = LeaveAllocation.objects.filter(
            employee=request.user.employee_profile,
            year=year
        ).select_related('time_off_type')
        serializer = LeaveAllocationSerializer(allocations, many=True)
        return Response(serializer.data)


class LeaveRequestViewSet(PermissionRequiredMixin, viewsets.ModelViewSet):
    """ViewSet for LeaveRequest management."""
    queryset = LeaveRequest.objects.select_related(
        'employee', 'employee__user', 'time_off_type',
        'manager_approved_by', 'hr_approved_by'
    )
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['employee', 'time_off_type', 'status']
    ordering_fields = ['start_date', 'created_at', 'status']
    ordering = ['-created_at']
    
    permission_required = {
        'list': 'leave.view',
        'retrieve': 'leave.view',
        'create': 'leave.create',
        'update': 'leave.update',
        'partial_update': 'leave.update',
        'destroy': 'leave.delete',
        'my_requests': 'default',
        'pending_approval': 'leave.approve_manager',
        'submit': 'leave.create',
        'approve_manager': 'leave.approve_manager',
        'refuse_manager': 'leave.approve_manager',
        'approve_hr': 'leave.approve_hr',
        'refuse_hr': 'leave.approve_hr',
        'cancel': 'leave.update',
        'history': 'leave.view',
    }

    def get_serializer_class(self):
        if self.action == 'list':
            return LeaveRequestListSerializer
        return LeaveRequestSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        
        try:
            employee = user.employee_profile
        except Employee.DoesNotExist:
            return queryset.none()

        # Users with view_all permission see everything
        if user_has_permission(user, 'leave.view_all'):
            return queryset

        # Users with manager permission see their own + direct reports
        if user_has_permission(user, 'leave.approve_manager'):
            return queryset.filter(
                Q(employee=employee) |
                Q(employee__line_manager=employee)
            )

        # Regular employees see only their own
        return queryset.filter(employee=employee)

    @action(detail=False, methods=['get'])
    def my_requests(self, request):
        """Get current user's leave requests."""
        status_filter = request.query_params.get('status')
        year = request.query_params.get('year')
        
        queryset = LeaveRequest.objects.filter(
            employee=request.user.employee_profile
        )
        
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if year:
            queryset = queryset.filter(start_date__year=year)
        
        serializer = LeaveRequestListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def pending_approval(self, request):
        """Get requests pending approval (for managers/HR)."""
        employee = request.user.employee_profile
        
        if user_has_permission(request.user, 'leave.approve_hr'):
            # HR sees requests pending HR approval
            queryset = LeaveRequest.objects.filter(
                status=LeaveRequest.Status.MANAGER_APPROVED
            )
        elif user_has_permission(request.user, 'leave.approve_manager'):
            # Managers see requests from their direct reports pending manager approval
            queryset = LeaveRequest.objects.filter(
                employee__line_manager=employee,
                status=LeaveRequest.Status.PENDING
            )
        else:
            queryset = LeaveRequest.objects.none()

        serializer = LeaveRequestListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        """Submit a draft leave request."""
        leave_request = self.get_object()
        
        # Check ownership
        if leave_request.employee != request.user.employee_profile:
            return Response(
                {'detail': 'You can only submit your own requests.'},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            old_status = leave_request.status
            leave_request.submit()
            
            # Log the action
            LeaveRequestLog.objects.create(
                leave_request=leave_request,
                action='submitted',
                old_status=old_status,
                new_status=leave_request.status,
                performed_by=request.user.employee_profile
            )
            
            serializer = LeaveRequestSerializer(leave_request)
            return Response(serializer.data)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=True, 
        methods=['post'], 
        permission_classes=[IsAuthenticated, CanApproveAsManager]
    )
    def approve_manager(self, request, pk=None):
        """Manager approves a leave request."""
        leave_request = self.get_object()
        serializer = LeaveRequestActionSerializer(
            data=request.data,
            context={'action': 'approve_manager'}
        )
        serializer.is_valid(raise_exception=True)

        try:
            leave_request = LeaveRequestService.process_approval(
                leave_request=leave_request,
                approver=request.user.employee_profile,
                action='approve_manager',
                comments=serializer.validated_data.get('comments', '')
            )
            return Response(LeaveRequestSerializer(leave_request).data)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[IsAuthenticated, CanApproveAsManager]
    )
    def refuse_manager(self, request, pk=None):
        """Manager refuses a leave request."""
        leave_request = self.get_object()
        serializer = LeaveRequestActionSerializer(
            data=request.data,
            context={'action': 'refuse_manager'}
        )
        serializer.is_valid(raise_exception=True)

        try:
            leave_request = LeaveRequestService.process_approval(
                leave_request=leave_request,
                approver=request.user.employee_profile,
                action='refuse_manager',
                reason=serializer.validated_data.get('reason', '')
            )
            return Response(LeaveRequestSerializer(leave_request).data)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[IsAuthenticated, CanApproveAsHR]
    )
    def approve_hr(self, request, pk=None):
        """HR approves a leave request (final approval)."""
        leave_request = self.get_object()
        serializer = LeaveRequestActionSerializer(
            data=request.data,
            context={'action': 'approve_hr'}
        )
        serializer.is_valid(raise_exception=True)

        try:
            leave_request = LeaveRequestService.process_approval(
                leave_request=leave_request,
                approver=request.user.employee_profile,
                action='approve_hr',
                comments=serializer.validated_data.get('comments', '')
            )
            return Response(LeaveRequestSerializer(leave_request).data)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=True,
        methods=['post'],
        permission_classes=[IsAuthenticated, CanApproveAsHR]
    )
    def refuse_hr(self, request, pk=None):
        """HR refuses a leave request."""
        leave_request = self.get_object()
        serializer = LeaveRequestActionSerializer(
            data=request.data,
            context={'action': 'refuse_hr'}
        )
        serializer.is_valid(raise_exception=True)

        try:
            leave_request = LeaveRequestService.process_approval(
                leave_request=leave_request,
                approver=request.user.employee_profile,
                action='refuse_hr',
                reason=serializer.validated_data.get('reason', '')
            )
            return Response(LeaveRequestSerializer(leave_request).data)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel a leave request."""
        leave_request = self.get_object()
        
        # Check ownership or HR permission
        employee = request.user.employee_profile
        is_owner = leave_request.employee == employee
        has_hr_permission = user_has_permission(request.user, 'leave.approve_hr')
        
        if not is_owner and not has_hr_permission:
            return Response(
                {'detail': 'You can only cancel your own requests.'},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            old_status = leave_request.status
            leave_request.cancel()
            
            LeaveRequestLog.objects.create(
                leave_request=leave_request,
                action='cancelled',
                old_status=old_status,
                new_status=leave_request.status,
                performed_by=employee
            )
            
            return Response(LeaveRequestSerializer(leave_request).data)
        except Exception as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get'])
    def history(self, request, pk=None):
        """Get leave request history/audit log."""
        leave_request = self.get_object()
        logs = leave_request.logs.all()
        serializer = LeaveRequestLogSerializer(logs, many=True)
        return Response(serializer.data)


class LeaveReportViewSet(PermissionRequiredMixin, viewsets.ViewSet):
    """ViewSet for leave reports."""
    
    permission_required = {
        'department_summary': 'report.view',
        'employee_calendar': 'report.view',
        'time_off_summary': 'report.view',
        'upcoming_leaves': 'report.view',
        'employee_history': 'report.view',
    }

    @action(detail=False, methods=['get'])
    def department_summary(self, request):
        """Get leave summary by department."""
        year = int(request.query_params.get('year', timezone.now().year))
        department_id = request.query_params.get('department')

        departments = Department.objects.all()
        if department_id:
            departments = departments.filter(id=department_id)

        result = []
        for dept in departments:
            summary = ReportService.get_department_leave_summary(dept, year)
            result.append({
                'department': DepartmentSerializer(dept).data,
                'employee_count': summary['employee_count'],
                'pending_requests': summary['pending_requests'],
                'approved_requests': summary['approved_requests'],
                'by_type': summary['by_type'],
                'year': year
            })

        return Response(result)

    @action(detail=False, methods=['get'])
    def employee_calendar(self, request):
        """Get approved leaves for calendar view."""
        year = int(request.query_params.get('year', timezone.now().year))
        month = request.query_params.get('month')
        department_id = request.query_params.get('department')

        department = None
        if department_id:
            try:
                department = Department.objects.get(id=department_id)
            except Department.DoesNotExist:
                pass

        if month:
            # Use ReportService for monthly calendar
            calendar_data = ReportService.get_leave_calendar(
                year=year,
                month=int(month),
                department=department
            )
        else:
            # Return all approved leaves for the year
            queryset = LeaveRequest.objects.filter(
                status=LeaveRequest.Status.APPROVED,
                start_date__year=year
            ).select_related('employee', 'employee__user', 'time_off_type')

            if department:
                queryset = queryset.filter(employee__department=department)

            calendar_data = []
            for req in queryset:
                calendar_data.append({
                    'id': req.id,
                    'title': f"{req.employee.name} - {req.time_off_type.name}",
                    'start': req.start_date.isoformat(),
                    'end': req.end_date.isoformat(),
                    'employee_id': req.employee.id,
                    'employee_name': req.employee.name,
                    'leave_type': req.time_off_type.name,
                    'number_of_days': req.number_of_days
                })

        return Response(calendar_data)

    @action(detail=False, methods=['get'])
    def time_off_summary(self, request):
        """Get summary of time off usage by type."""
        year = int(request.query_params.get('year', timezone.now().year))
        
        time_off_types = TimeOffType.objects.filter(is_active=True)
        
        result = []
        for ttype in time_off_types:
            allocations = LeaveAllocation.objects.filter(
                time_off_type=ttype,
                year=year
            )
            
            total_allocated = sum(a.total_days for a in allocations)
            total_used = sum(a.used_days for a in allocations)
            total_pending = sum(a.pending_days for a in allocations)
            
            result.append({
                'time_off_type': TimeOffTypeSerializer(ttype).data,
                'total_allocated_days': total_allocated,
                'total_used_days': total_used,
                'total_pending_days': total_pending,
                'utilization_percentage': (
                    round((float(total_used) / float(total_allocated)) * 100, 2)
                    if total_allocated > 0 else 0
                ),
                'year': year
            })

        return Response(result)

    @action(detail=False, methods=['get'])
    def upcoming_leaves(self, request):
        """Get upcoming approved leaves."""
        days_ahead = int(request.query_params.get('days', 30))
        department_id = request.query_params.get('department')

        department = None
        if department_id:
            try:
                department = Department.objects.get(id=department_id)
            except Department.DoesNotExist:
                pass

        upcoming = ReportService.get_upcoming_leaves(
            days_ahead=days_ahead,
            department=department
        )
        return Response(upcoming)

    @action(detail=False, methods=['get'])
    def employee_history(self, request):
        """Get complete leave history for an employee."""
        employee_id = request.query_params.get('employee_id')
        year = int(request.query_params.get('year', timezone.now().year))

        if not employee_id:
            return Response(
                {'detail': 'employee_id is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            employee = Employee.objects.get(id=employee_id)
        except Employee.DoesNotExist:
            return Response(
                {'detail': 'Employee not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        history = ReportService.get_employee_leave_history(employee, year)
        return Response(history)