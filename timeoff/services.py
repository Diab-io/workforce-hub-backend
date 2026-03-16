from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.core.exceptions import ValidationError
from decimal import Decimal
from datetime import date, timedelta
from typing import List, Optional, Dict, Any
from employee_management.models import Employee, Department
from .models import (
    TimeOffType,
    LeaveAllocation,
    LeaveRequest,
    LeaveRequestLog
)


class LeaveCalculationService:
    """Service for leave-related calculations."""

    @staticmethod
    def calculate_business_days(start_date: date, end_date: date, 
                                exclude_weekends: bool = True) -> Decimal:
        """
        Calculate number of business days between two dates.
        
        Args:
            start_date: Start date (inclusive)
            end_date: End date (inclusive)
            exclude_weekends: If True, excludes Saturday and Sunday
        
        Returns:
            Number of days as Decimal
        """
        if end_date < start_date:
            raise ValidationError("End date cannot be before start date.")
        
        total_days = 0
        current = start_date
        
        while current <= end_date:
            if exclude_weekends:
                # Monday=0, Sunday=6
                if current.weekday() < 5:  # Weekday
                    total_days += 1
            else:
                total_days += 1
            current += timedelta(days=1)
        
        return Decimal(str(total_days))

    @staticmethod
    def get_employee_balance(employee: Employee, time_off_type: TimeOffType, 
                            year: int = None) -> Dict[str, Decimal]:
        """
        Get leave balance for an employee.
        
        Returns:
            Dictionary with allocated, used, pending, and available days
        """
        year = year or timezone.now().year
        
        try:
            allocation = LeaveAllocation.objects.get(
                employee=employee,
                time_off_type=time_off_type,
                year=year
            )
            return {
                'allocated': allocation.allocated_days,
                'carried_forward': allocation.carried_forward_days,
                'total': allocation.total_days,
                'used': allocation.used_days,
                'pending': allocation.pending_days,
                'available': allocation.available_days
            }
        except LeaveAllocation.DoesNotExist:
            return {
                'allocated': Decimal('0'),
                'carried_forward': Decimal('0'),
                'total': Decimal('0'),
                'used': Decimal('0'),
                'pending': Decimal('0'),
                'available': Decimal('0')
            }


class AllocationService:
    """Service for leave allocation operations."""

    @staticmethod
    @transaction.atomic
    def create_yearly_allocations(year: int, 
                                  time_off_type: Optional[TimeOffType] = None,
                                  department: Optional[Department] = None,
                                  carry_forward: bool = True,
                                  allocated_by: Optional[Employee] = None) -> Dict[str, int]:
        """
        Create yearly allocations for employees.
        
        Args:
            year: Year to create allocations for
            time_off_type: Specific type, or None for all active types
            department: Specific department, or None for all
            carry_forward: Whether to carry forward unused days from previous year
            allocated_by: Employee who is creating the allocations
        
        Returns:
            Dictionary with counts of created and updated allocations
        """
        # Get target time off types
        if time_off_type:
            types = [time_off_type]
        else:
            types = TimeOffType.objects.filter(is_active=True)
        
        # Get target employees
        employees = Employee.objects.filter(is_active=True)
        if department:
            employees = employees.filter(department=department)
        
        created_count = 0
        updated_count = 0
        
        for employee in employees:
            for ttype in types:
                # Calculate carry forward days
                carried_forward = Decimal('0')
                if carry_forward and ttype.can_carry_forward:
                    previous_year = year - 1
                    try:
                        prev_allocation = LeaveAllocation.objects.get(
                            employee=employee,
                            time_off_type=ttype,
                            year=previous_year
                        )
                        available = prev_allocation.available_days
                        if ttype.max_carry_forward_days:
                            carried_forward = min(available, ttype.max_carry_forward_days)
                        else:
                            carried_forward = available
                    except LeaveAllocation.DoesNotExist:
                        pass
                
                allocation, created = LeaveAllocation.objects.update_or_create(
                    employee=employee,
                    time_off_type=ttype,
                    year=year,
                    defaults={
                        'allocated_days': ttype.default_days,
                        'carried_forward_days': carried_forward,
                        'allocated_by': allocated_by
                    }
                )
                
                if created:
                    created_count += 1
                else:
                    updated_count += 1
        
        return {
            'created': created_count,
            'updated': updated_count
        }

    @staticmethod
    @transaction.atomic
    def bulk_allocate(employee_ids: List[int], 
                     time_off_type: TimeOffType,
                     year: int,
                     days: Decimal,
                     carried_forward: Decimal = Decimal('0'),
                     notes: str = '',
                     allocated_by: Optional[Employee] = None) -> Dict[str, Any]:
        """
        Bulk allocate days to multiple employees.
        
        Returns:
            Dictionary with success and error details
        """
        employees = Employee.objects.filter(id__in=employee_ids, is_active=True)
        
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
                        'allocated_days': days,
                        'carried_forward_days': carried_forward,
                        'notes': notes,
                        'allocated_by': allocated_by
                    }
                )
                if was_created:
                    created.append(employee.id)
                else:
                    updated.append(employee.id)
            except Exception as e:
                errors.append({
                    'employee_id': employee.id,
                    'error': str(e)
                })
        
        return {
            'created': created,
            'updated': updated,
            'errors': errors
        }


class LeaveRequestService:
    """Service for leave request operations."""

    @staticmethod
    def check_availability(employee: Employee, time_off_type: TimeOffType,
                          start_date: date, end_date: date, 
                          days: Decimal) -> Dict[str, Any]:
        """
        Check if leave can be requested.
        
        Returns:
            Dictionary with is_available flag and messages
        """
        year = start_date.year
        messages = []
        
        # Check allocation exists
        try:
            allocation = LeaveAllocation.objects.get(
                employee=employee,
                time_off_type=time_off_type,
                year=year
            )
        except LeaveAllocation.DoesNotExist:
            return {
                'is_available': False,
                'messages': [f"No allocation for {time_off_type.name} in {year}."]
            }
        
        # Check balance
        if days > allocation.available_days:
            messages.append(
                f"Insufficient balance. Available: {allocation.available_days}, "
                f"Requested: {days}"
            )
            return {'is_available': False, 'messages': messages}
        
        # Check minimum notice
        if time_off_type.min_notice_days > 0:
            min_start = timezone.now().date() + timedelta(days=time_off_type.min_notice_days)
            if start_date < min_start:
                messages.append(
                    f"Minimum {time_off_type.min_notice_days} days notice required."
                )
                return {'is_available': False, 'messages': messages}
        
        # Check max consecutive days
        if time_off_type.max_consecutive_days and days > time_off_type.max_consecutive_days:
            messages.append(
                f"Maximum {time_off_type.max_consecutive_days} consecutive days allowed."
            )
            return {'is_available': False, 'messages': messages}
        
        # Check overlapping requests
        overlapping = LeaveRequest.objects.filter(
            employee=employee,
            status__in=[
                LeaveRequest.Status.PENDING,
                LeaveRequest.Status.MANAGER_APPROVED,
                LeaveRequest.Status.APPROVED
            ],
            start_date__lte=end_date,
            end_date__gte=start_date
        )
        
        if overlapping.exists():
            messages.append("Overlapping leave request exists.")
            return {'is_available': False, 'messages': messages}
        
        return {'is_available': True, 'messages': []}

    @staticmethod
    @transaction.atomic
    def process_approval(leave_request: LeaveRequest, 
                        approver: Employee,
                        action: str,
                        comments: str = '',
                        reason: str = '') -> LeaveRequest:
        """
        Process approval action on leave request.
        
        Args:
            leave_request: The request to process
            approver: Employee performing the action
            action: One of 'approve_manager', 'refuse_manager', 'approve_hr', 'refuse_hr'
            comments: Optional comments
            reason: Required for refusals
        
        Returns:
            Updated LeaveRequest
        """
        old_status = leave_request.status
        
        if action == 'approve_manager':
            leave_request.approve_by_manager(approver, comments)
        elif action == 'refuse_manager':
            if not reason:
                raise ValidationError("Refusal reason is required.")
            leave_request.refuse_by_manager(approver, reason)
        elif action == 'approve_hr':
            leave_request.approve_by_hr(approver, comments)
        elif action == 'refuse_hr':
            if not reason:
                raise ValidationError("Refusal reason is required.")
            leave_request.refuse_by_hr(approver, reason)
        else:
            raise ValidationError(f"Invalid action: {action}")
        
        # Create log
        LeaveRequestLog.objects.create(
            leave_request=leave_request,
            action=action,
            old_status=old_status,
            new_status=leave_request.status,
            performed_by=approver,
            comments=comments or reason
        )
        
        return leave_request


class ReportService:
    """Service for generating reports."""

    @staticmethod
    def get_department_leave_summary(department: Department, 
                                     year: int = None) -> Dict[str, Any]:
        """Get leave summary for a department."""
        year = year or timezone.now().year
        employees = department.employees.filter(is_active=True)
        
        summary = {
            'department': department.name,
            'year': year,
            'employee_count': employees.count(),
            'by_type': [],
            'pending_requests': 0,
            'approved_requests': 0
        }
        
        # Count requests
        summary['pending_requests'] = LeaveRequest.objects.filter(
            employee__in=employees,
            status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.MANAGER_APPROVED],
            start_date__year=year
        ).count()
        
        summary['approved_requests'] = LeaveRequest.objects.filter(
            employee__in=employees,
            status=LeaveRequest.Status.APPROVED,
            start_date__year=year
        ).count()
        
        # Summary by time off type
        for ttype in TimeOffType.objects.filter(is_active=True):
            allocations = LeaveAllocation.objects.filter(
                employee__in=employees,
                time_off_type=ttype,
                year=year
            )
            
            total_allocated = sum(a.total_days for a in allocations)
            total_used = sum(a.used_days for a in allocations)
            total_available = sum(a.available_days for a in allocations)
            
            summary['by_type'].append({
                'type': ttype.name,
                'total_allocated': total_allocated,
                'total_used': total_used,
                'total_available': total_available,
                'utilization_rate': (
                    round((total_used / total_allocated) * 100, 2)
                    if total_allocated > 0 else 0
                )
            })
        
        return summary

    @staticmethod
    def get_employee_leave_history(employee: Employee, 
                                   year: int = None) -> Dict[str, Any]:
        """Get complete leave history for an employee."""
        year = year or timezone.now().year
        
        history = {
            'employee': employee.name,
            'employee_id': employee.id,
            'year': year,
            'allocations': [],
            'requests': []
        }
        
        # Get allocations
        allocations = LeaveAllocation.objects.filter(
            employee=employee,
            year=year
        ).select_related('time_off_type')
        
        for allocation in allocations:
            history['allocations'].append({
                'type': allocation.time_off_type.name,
                'allocated': allocation.allocated_days,
                'carried_forward': allocation.carried_forward_days,
                'total': allocation.total_days,
                'used': allocation.used_days,
                'pending': allocation.pending_days,
                'available': allocation.available_days
            })
        
        # Get requests
        requests = LeaveRequest.objects.filter(
            employee=employee,
            start_date__year=year
        ).select_related('time_off_type').order_by('-start_date')
        
        for req in requests:
            history['requests'].append({
                'id': req.id,
                'type': req.time_off_type.name,
                'start_date': req.start_date.isoformat(),
                'end_date': req.end_date.isoformat(),
                'days': req.number_of_days,
                'status': req.get_status_display(),
                'created_at': req.created_at.isoformat()
            })
        
        return history

    @staticmethod
    def get_upcoming_leaves(days_ahead: int = 30, 
                           department: Optional[Department] = None) -> List[Dict[str, Any]]:
        """Get upcoming approved leaves."""
        today = timezone.now().date()
        end_date = today + timedelta(days=days_ahead)
        
        queryset = LeaveRequest.objects.filter(
            status=LeaveRequest.Status.APPROVED,
            start_date__gte=today,
            start_date__lte=end_date
        ).select_related('employee', 'employee__user', 'time_off_type')
        
        if department:
            queryset = queryset.filter(employee__department=department)
        
        upcoming = []
        for req in queryset.order_by('start_date'):
            upcoming.append({
                'employee': req.employee.name,
                'department': req.employee.department.name if req.employee.department else None,
                'type': req.time_off_type.name,
                'start_date': req.start_date.isoformat(),
                'end_date': req.end_date.isoformat(),
                'days': req.number_of_days
            })
        
        return upcoming

    @staticmethod
    def get_leave_calendar(year: int, month: int, 
                          department: Optional[Department] = None) -> List[Dict[str, Any]]:
        """Get calendar view of leaves for a month."""
        from calendar import monthrange
        
        _, last_day = monthrange(year, month)
        start_date = date(year, month, 1)
        end_date = date(year, month, last_day)
        
        queryset = LeaveRequest.objects.filter(
            status=LeaveRequest.Status.APPROVED,
            start_date__lte=end_date,
            end_date__gte=start_date
        ).select_related('employee', 'employee__user', 'time_off_type')
        
        if department:
            queryset = queryset.filter(employee__department=department)
        
        calendar_data = []
        for req in queryset:
            calendar_data.append({
                'id': req.id,
                'title': f"{req.employee.name} - {req.time_off_type.name}",
                'start': max(req.start_date, start_date).isoformat(),
                'end': min(req.end_date, end_date).isoformat(),
                'employee_id': req.employee.id,
                'employee_name': req.employee.name,
                'leave_type': req.time_off_type.name
            })
        
        return calendar_data