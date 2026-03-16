from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from decimal import Decimal

from .models import (
    TimeOffType,
    LeaveAllocation,
    LeaveRequest,
    LeaveRequestLog
)
from employee_management.models import Department, Employee
from employee_management.serializers import EmployeeSummarySerializer, DepartmentSerializer
from .services import LeaveRequestService

User = get_user_model()


class TimeOffTypeSerializer(serializers.ModelSerializer):
    """Serializer for TimeOffType model."""

    class Meta:
        model = TimeOffType
        fields = [
            'id', 'name', 'code', 'description', 'default_days',
            'accrual_type', 'requires_attachment', 'max_consecutive_days',
            'min_notice_days', 'can_carry_forward', 'max_carry_forward_days',
            'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class LeaveAllocationSerializer(serializers.ModelSerializer):
    """Serializer for LeaveAllocation model."""
    employee_name = serializers.CharField(source='employee.name', read_only=True)
    employee_id = serializers.CharField(source='employee.id', read_only=True)
    time_off_type_name = serializers.CharField(source='time_off_type.name', read_only=True)
    allocated_by_name = serializers.SerializerMethodField()
    total_days = serializers.DecimalField(max_digits=5, decimal_places=2, read_only=True)
    used_days = serializers.DecimalField(max_digits=5, decimal_places=2, read_only=True)
    pending_days = serializers.DecimalField(max_digits=5, decimal_places=2, read_only=True)
    available_days = serializers.DecimalField(max_digits=5, decimal_places=2, read_only=True)

    class Meta:
        model = LeaveAllocation
        fields = [
            'id', 'employee', 'employee_name', 'employee_id',
            'time_off_type', 'time_off_type_name', 'year',
            'allocated_days', 'carried_forward_days', 'total_days',
            'used_days', 'pending_days', 'available_days',
            'notes', 'allocated_by', 'allocated_by_name',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['allocated_by', 'created_at', 'updated_at']

    def get_allocated_by_name(self, obj):
        if obj.allocated_by:
            return obj.allocated_by.name
        return None


class BulkAllocationSerializer(serializers.Serializer):
    """Serializer for bulk leave allocation."""
    time_off_type = serializers.PrimaryKeyRelatedField(
        queryset=TimeOffType.objects.filter(is_active=True)
    )
    year = serializers.IntegerField(min_value=2020, max_value=2100)
    allocated_days = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal('0')
    )
    carried_forward_days = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal('0'),
        default=Decimal('0')
    )
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    
    # Target selection - one of these must be provided
    employee_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True
    )
    department_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True
    )
    all_active_employees = serializers.BooleanField(default=False)

    def validate(self, data):
        """Ensure at least one target selection is provided."""
        employee_ids = data.get('employee_ids', [])
        department_ids = data.get('department_ids', [])
        all_active = data.get('all_active_employees', False)

        if not employee_ids and not department_ids and not all_active:
            raise serializers.ValidationError(
                "You must specify employee_ids, department_ids, or all_active_employees."
            )
        return data

    def get_target_employees(self):
        """Get list of employees to allocate to."""
        employee_ids = self.validated_data.get('employee_ids', [])
        department_ids = self.validated_data.get('department_ids', [])
        all_active = self.validated_data.get('all_active_employees', False)

        employees = Employee.objects.filter(is_active=True)

        if all_active:
            return employees

        if department_ids:
            dept_employees = employees.filter(department_id__in=department_ids)
            if employee_ids:
                individual_employees = employees.filter(id__in=employee_ids)
                return (dept_employees | individual_employees).distinct()
            return dept_employees

        if employee_ids:
            return employees.filter(id__in=employee_ids)

        return Employee.objects.none()

    @transaction.atomic
    def create_allocations(self, allocated_by):
        """Create allocations for target employees."""
        employees = self.get_target_employees()
        time_off_type = self.validated_data['time_off_type']
        year = self.validated_data['year']
        allocated_days = self.validated_data['allocated_days']
        carried_forward_days = self.validated_data.get('carried_forward_days', Decimal('0'))
        notes = self.validated_data.get('notes', '')

        created = []
        updated = []
        errors = []

        for employee in employees:
            try:
                allocation, was_created = LeaveAllocation.objects.update_or_create(
                    employee=employee,
                    time_off_type=time_off_type,
                    year=year,
                    defaults={
                        'allocated_days': allocated_days,
                        'carried_forward_days': carried_forward_days,
                        'notes': notes,
                        'allocated_by': allocated_by
                    }
                )
                if was_created:
                    created.append(allocation)
                else:
                    updated.append(allocation)
            except Exception as e:
                errors.append({
                    'employee_id': employee.id,
                    'employee_name': employee.name,
                    'error': str(e)
                })

        return {
            'created_count': len(created),
            'updated_count': len(updated),
            'error_count': len(errors),
            'errors': errors
        }


class LeaveRequestListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for leave request lists."""
    employee_name = serializers.CharField(source='employee.name', read_only=True)
    employee_id = serializers.CharField(source='employee.id', read_only=True)
    time_off_type_name = serializers.CharField(source='time_off_type.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = LeaveRequest
        fields = [
            'id', 'employee', 'employee_name', 'employee_id',
            'time_off_type', 'time_off_type_name',
            'start_date', 'end_date', 'number_of_days',
            'status', 'status_display', 'created_at'
        ]


class LeaveRequestSerializer(serializers.ModelSerializer):
    """Full serializer for LeaveRequest model."""
    employee_name = serializers.CharField(source='employee.name', read_only=True)
    employee_id = serializers.CharField(source='employee.id', read_only=True)
    time_off_type_name = serializers.CharField(source='time_off_type.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    manager_approved_by_name = serializers.SerializerMethodField()
    hr_approved_by_name = serializers.SerializerMethodField()
    available_balance = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = [
            'id', 'employee', 'employee_name', 'employee_id',
            'time_off_type', 'time_off_type_name',
            'start_date', 'end_date', 'number_of_days', 'reason',
            'attachment', 'status', 'status_display',
            'manager_approved_by', 'manager_approved_by_name',
            'manager_approved_at', 'manager_comments',
            'hr_approved_by', 'hr_approved_by_name',
            'hr_approved_at', 'hr_comments',
            'refusal_reason', 'available_balance',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'employee', 'status', 'manager_approved_by', 'manager_approved_at',
            'manager_comments', 'hr_approved_by', 'hr_approved_at',
            'hr_comments', 'refusal_reason', 'created_at', 'updated_at'
        ]

    def get_manager_approved_by_name(self, obj):
        if obj.manager_approved_by:
            return obj.manager_approved_by.name
        return None

    def get_hr_approved_by_name(self, obj):
        if obj.hr_approved_by:
            return obj.hr_approved_by.name
        return None

    def get_available_balance(self, obj):
        """Get available balance for this leave type."""
        try:
            allocation = LeaveAllocation.objects.get(
                employee=obj.employee,
                time_off_type=obj.time_off_type,
                year=obj.start_date.year
            )
            return allocation.available_days
        except LeaveAllocation.DoesNotExist:
            return Decimal('0')

    def validate(self, data):
        """Validate leave request data."""
        employee = self.context['request'].user.employee_profile
        time_off_type = data.get('time_off_type')
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        number_of_days = data.get('number_of_days')

        # Use service to check availability
        availability = LeaveRequestService.check_availability(
            employee=employee,
            time_off_type=time_off_type,
            start_date=start_date,
            end_date=end_date,
            days=number_of_days
        )

        if not availability['is_available']:
            raise serializers.ValidationError({
                'non_field_errors': availability['messages']
            })

        return data

    def create(self, validated_data):
        """Create leave request for the current user."""
        validated_data['employee'] = self.context['request'].user.employee_profile
        validated_data['status'] = LeaveRequest.Status.DRAFT
        return super().create(validated_data)


class LeaveRequestActionSerializer(serializers.Serializer):
    """Serializer for leave request actions (approve/refuse)."""
    comments = serializers.CharField(required=False, allow_blank=True, default='')
    reason = serializers.CharField(required=False, allow_blank=True)

    def validate(self, data):
        action = self.context.get('action')
        if action in ['refuse_manager', 'refuse_hr'] and not data.get('reason'):
            raise serializers.ValidationError({
                'reason': 'Refusal reason is required.'
            })
        return data


class LeaveRequestLogSerializer(serializers.ModelSerializer):
    """Serializer for LeaveRequestLog model."""
    performed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequestLog
        fields = [
            'id', 'leave_request', 'action', 'old_status', 'new_status',
            'performed_by', 'performed_by_name', 'comments', 'created_at'
        ]

    def get_performed_by_name(self, obj):
        if obj.performed_by:
            return obj.performed_by.name
        return None


class EmployeeLeaveBalanceSerializer(serializers.Serializer):
    """Serializer for employee leave balance summary."""
    time_off_type = TimeOffTypeSerializer()
    allocated_days = serializers.DecimalField(max_digits=5, decimal_places=2)
    carried_forward_days = serializers.DecimalField(max_digits=5, decimal_places=2)
    total_days = serializers.DecimalField(max_digits=5, decimal_places=2)
    used_days = serializers.DecimalField(max_digits=5, decimal_places=2)
    pending_days = serializers.DecimalField(max_digits=5, decimal_places=2)
    available_days = serializers.DecimalField(max_digits=5, decimal_places=2)


class DepartmentLeaveReportSerializer(serializers.Serializer):
    """Serializer for department leave report."""
    employee = EmployeeSummarySerializer()
    allocations = LeaveAllocationSerializer(many=True)
    pending_requests_count = serializers.IntegerField()
    approved_requests_count = serializers.IntegerField()