from django.contrib import admin
from employee_management.models import Employee, EmployeeOnboarding, EmployeeOnboardingChecklist, Department
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from auth_users.models import User

# Register your models here.

class EmployeeInline(admin.StackedInline):
    model = Employee
    can_delete = False
    verbose_name_plural = "employee"

# class UserAdmin(BaseUserAdmin):
#     inlines = [EmployeeInline]

class OnboardingChecklistInline(admin.StackedInline):
    model = EmployeeOnboardingChecklist
    can_delete = False
    verbose_name_plural = "checklist"

@admin.register(EmployeeOnboarding)
class OnboardingAdmin(admin.ModelAdmin):
    inlines = [OnboardingChecklistInline]

admin.site.unregister(User)

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active")
    list_filter = ("is_staff", "is_active")
    inlines = [EmployeeInline]

    ordering = ("email",)

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "password1", "password2"),
        }),
    )

    search_fields = ("email", "first_name", "last_name")

# admin.site.unregister(User)
# admin.site.register(User, UserAdmin)
admin.site.register(Department)
