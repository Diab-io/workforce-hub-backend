from django.db import models
from auth_users.models import User

class Employee(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='employee_profile',null=True, blank=True)
    name = models.CharField(max_length=225)
    position = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=50, null=True, blank=True)
    address = models.CharField(max_length=255, null=True, blank=True)
    work_location = models.CharField(max_length=150, null=True, blank=True)
    tax_info = models.CharField(max_length=150, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    email = models.EmailField(blank=True, null=True, unique=True,)
    department = models.ForeignKey(
        "Department",
        on_delete=models.SET_NULL,
        related_name="employees",
        null=True,
        blank=True
    )
    line_manager = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='direct_reports'
    )
    hire_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hr_employee"

    def __str__(self):
        return self.name


class Department(models.Model):
    name = models.CharField(max_length=50, blank=False, null=False)
    manager = models.OneToOneField(
        "Employee",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="managed_department"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class EmployeeOnboarding(models.Model):
    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name='employee_onboarding')
    start_date = models.DateField()
    end_date = models.DateField()
    onboarding_completed = models.BooleanField(default=False)

    class Meta:
        db_table = "hr_employee_onboarding"

    def __str__(self):
        return f"Onboarding for {self.employee}"

    @property
    def duration(self):
        """Returns the number of days in the onboarding period"""
        return (self.end_date - self.start_date).days


class EmployeeOnboardingChecklist(models.Model):
    activity = models.CharField(max_length=300)
    scheduled_date = models.DateField()
    employee_onboarding = models.ForeignKey(
        EmployeeOnboarding,
        on_delete=models.CASCADE,
        related_name='checklists'
    )
    responsible = models.ForeignKey(
        Employee,
        on_delete=models.DO_NOTHING,
        related_name='checklist_items',
    )
    completed = models.BooleanField(default=False)

    class Meta:
        db_table = "hr_employee_onboarding_checklist"


class Asset(models.Model):
    CATEGORY_CHOICES = [
        ('electronics', 'Electronics'),
        ('furniture', 'Furniture'),
        ('access', 'Access Card / Keys'),
        ('uniform', 'Uniform'),
        ('other', 'Other'),
    ]

    name = models.CharField(max_length=100)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    description = models.TextField(blank=True)

    serial_number = models.CharField(max_length=100, blank=True, null=True)
    asset_tag = models.CharField(max_length=100, unique=True, blank=True, null=True)
    model_number = models.CharField(max_length=100, blank=True, null=True)
    brand = models.CharField(max_length=100, blank=True, null=True)

    purchase_date = models.DateField(null=True, blank=True)
    purchase_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    vendor = models.CharField(max_length=200, blank=True)

    condition = models.CharField(max_length=20, default="good")
    warranty_expiry = models.DateField(null=True, blank=True)

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hr_asset"

    def __str__(self):
        return f"{self.name} ({self.asset_tag})"


class AssetAssignment(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='asset_assignments')
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name='assignments')
    assigned_on = models.DateField(auto_now_add=True)
    returned_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ('asset', 'returned_on')
        db_table = "hr_asset_assignment"

    def __str__(self):
        return f"{self.asset} assigned to {self.employee}"

