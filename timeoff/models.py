from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
from decimal import Decimal
from employee_management.models import Employee

User = get_user_model()


class TimeOffType(models.Model):
    """Types of time off (Annual Leave, Sick Leave, etc.)."""
    
    class AccrualType(models.TextChoices):
        FIXED = 'fixed', 'Fixed Allocation'
        ACCRUAL = 'accrual', 'Monthly Accrual'

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    default_days = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
        help_text="Default number of days allocated per year"
    )
    accrual_type = models.CharField(
        max_length=20,
        choices=AccrualType.choices,
        default=AccrualType.FIXED
    )
    requires_attachment = models.BooleanField(
        default=False,
        help_text="Requires supporting document (e.g., medical certificate)"
    )
    max_consecutive_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum consecutive days allowed per request"
    )
    min_notice_days = models.PositiveIntegerField(
        default=0,
        help_text="Minimum days notice required before leave starts"
    )
    can_carry_forward = models.BooleanField(
        default=False,
        help_text="Can unused days be carried to next year"
    )
    max_carry_forward_days = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0'))],
        help_text="Maximum days that can be carried forward"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Time Off Type'
        verbose_name_plural = 'Time Off Types'

    def __str__(self):
        return self.name


class LeaveAllocation(models.Model):
    """Allocation of time off days to employees."""
    
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='leave_allocations'
    )
    time_off_type = models.ForeignKey(
        TimeOffType,
        on_delete=models.CASCADE,
        related_name='allocations'
    )
    year = models.PositiveIntegerField()
    allocated_days = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))]
    )
    carried_forward_days = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0'),
        validators=[MinValueValidator(Decimal('0'))]
    )
    notes = models.TextField(blank=True)
    allocated_by = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        related_name='allocations_given'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['employee', 'time_off_type', 'year']
        ordering = ['-year', 'employee', 'time_off_type']

    def __str__(self):
        return f"{self.employee} - {self.time_off_type} ({self.year})"

    @property
    def total_days(self):
        """Total available days including carried forward."""
        return self.allocated_days + self.carried_forward_days

    @property
    def used_days(self):
        """Calculate days used from approved leave requests."""
        from django.db.models import Sum
        approved_requests = self.employee.leave_requests.filter(
            time_off_type=self.time_off_type,
            status=LeaveRequest.Status.APPROVED,
            start_date__year=self.year
        )
        total = approved_requests.aggregate(total=Sum('number_of_days'))['total']
        return total or Decimal('0')

    @property
    def pending_days(self):
        """Calculate days in pending requests."""
        from django.db.models import Sum
        pending_requests = self.employee.leave_requests.filter(
            time_off_type=self.time_off_type,
            status__in=[
                LeaveRequest.Status.PENDING,
                LeaveRequest.Status.MANAGER_APPROVED
            ],
            start_date__year=self.year
        )
        total = pending_requests.aggregate(total=Sum('number_of_days'))['total']
        return total or Decimal('0')

    @property
    def available_days(self):
        """Calculate remaining available days."""
        return self.total_days - self.used_days - self.pending_days


class LeaveRequest(models.Model):
    """Leave request submitted by employees."""
    
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PENDING = 'pending', 'Pending Manager Approval'
        MANAGER_APPROVED = 'manager_approved', 'Manager Approved - Pending HR'
        APPROVED = 'approved', 'Approved'
        MANAGER_REFUSED = 'manager_refused', 'Refused by Manager'
        HR_REFUSED = 'hr_refused', 'Refused by HR'
        CANCELLED = 'cancelled', 'Cancelled'

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='leave_requests'
    )
    time_off_type = models.ForeignKey(
        TimeOffType,
        on_delete=models.PROTECT,
        related_name='leave_requests'
    )
    start_date = models.DateField()
    end_date = models.DateField()
    number_of_days = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.5'))]
    )
    reason = models.TextField(blank=True)
    attachment = models.FileField(
        upload_to='leave_attachments/%Y/%m/',
        null=True,
        blank=True
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )
    
    # Manager approval fields
    manager_approved_by = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='manager_approved_leaves'
    )
    manager_approved_at = models.DateTimeField(null=True, blank=True)
    manager_comments = models.TextField(blank=True)
    
    # HR approval fields
    hr_approved_by = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hr_approved_leaves'
    )
    hr_approved_at = models.DateTimeField(null=True, blank=True)
    hr_comments = models.TextField(blank=True)
    
    # Refusal reason (required when refusing)
    refusal_reason = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.employee} - {self.time_off_type} ({self.start_date} to {self.end_date})"

    def clean(self):
        """Validate leave request."""
        errors = {}
        
        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                errors['end_date'] = "End date cannot be before start date."
            
            # Check minimum notice period
            if self.time_off_type and self.time_off_type.min_notice_days > 0:
                min_start = timezone.now().date() + timezone.timedelta(
                    days=self.time_off_type.min_notice_days
                )
                if self.start_date < min_start:
                    errors['start_date'] = (
                        f"This leave type requires at least "
                        f"{self.time_off_type.min_notice_days} days notice."
                    )
            
            # Check max consecutive days
            if self.time_off_type and self.time_off_type.max_consecutive_days:
                if self.number_of_days > self.time_off_type.max_consecutive_days:
                    errors['number_of_days'] = (
                        f"Maximum consecutive days for this leave type is "
                        f"{self.time_off_type.max_consecutive_days}."
                    )
        
        # Check attachment requirement
        if (self.time_off_type and 
            self.time_off_type.requires_attachment and 
            not self.attachment and
            self.status not in [self.Status.DRAFT]):
            errors['attachment'] = "This leave type requires a supporting document."
        
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def submit(self):
        """Submit draft leave request for approval."""
        if self.status != self.Status.DRAFT:
            raise ValidationError("Only draft requests can be submitted.")
        self.status = self.Status.PENDING
        self.save()

    def approve_by_manager(self, manager, comments=''):
        """Manager approves the leave request."""
        if self.status != self.Status.PENDING:
            raise ValidationError("Only pending requests can be approved by manager.")
        
        self.manager_approved_by = manager
        self.manager_approved_at = timezone.now()
        self.manager_comments = comments
        self.status = self.Status.MANAGER_APPROVED
        self.save()

    def approve_by_hr(self, hr_employee, comments=''):
        """HR approves the leave request (final approval)."""
        if self.status != self.Status.MANAGER_APPROVED:
            raise ValidationError("Only manager-approved requests can be approved by HR.")
        
        self.hr_approved_by = hr_employee
        self.hr_approved_at = timezone.now()
        self.hr_comments = comments
        self.status = self.Status.APPROVED
        self.save()

    def refuse_by_manager(self, manager, reason):
        """Manager refuses the leave request."""
        if self.status != self.Status.PENDING:
            raise ValidationError("Only pending requests can be refused by manager.")
        if not reason:
            raise ValidationError("Refusal reason is required.")
        
        self.manager_approved_by = manager
        self.manager_approved_at = timezone.now()
        self.refusal_reason = reason
        self.status = self.Status.MANAGER_REFUSED
        self.save()

    def refuse_by_hr(self, hr_employee, reason):
        """HR refuses the leave request."""
        if self.status != self.Status.MANAGER_APPROVED:
            raise ValidationError("Only manager-approved requests can be refused by HR.")
        if not reason:
            raise ValidationError("Refusal reason is required.")
        
        self.hr_approved_by = hr_employee
        self.hr_approved_at = timezone.now()
        self.refusal_reason = reason
        self.status = self.Status.HR_REFUSED
        self.save()

    def cancel(self):
        """Cancel the leave request."""
        if self.status in [self.Status.APPROVED, self.Status.CANCELLED]:
            raise ValidationError("Cannot cancel approved or already cancelled requests.")
        self.status = self.Status.CANCELLED
        self.save()


class LeaveRequestLog(models.Model):
    """Audit log for leave request status changes."""
    
    leave_request = models.ForeignKey(
        LeaveRequest,
        on_delete=models.CASCADE,
        related_name='logs'
    )
    action = models.CharField(max_length=50)
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20)
    performed_by = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True
    )
    comments = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.leave_request} - {self.action} at {self.created_at}"