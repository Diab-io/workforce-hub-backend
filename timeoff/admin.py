from django.contrib import admin
from django.utils.html import format_html
# from employee_management.models import Department, Employee
from .models import (
    TimeOffType,
    LeaveAllocation,
    LeaveRequest,
    LeaveRequestLog
)


@admin.register(TimeOffType)
class TimeOffTypeAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'code', 'default_days', 'accrual_type',
        'requires_attachment', 'is_active'
    ]
    list_filter = ['accrual_type', 'requires_attachment', 'can_carry_forward', 'is_active']
    search_fields = ['name', 'code']
    list_editable = ['is_active']

    def color_preview(self, obj):
        return format_html(
            '<span style="background-color: {}; padding: 2px 10px; border-radius: 3px;">{}</span>',
            obj.color, obj.color
        )
    color_preview.short_description = 'Color'


@admin.register(LeaveAllocation)
class LeaveAllocationAdmin(admin.ModelAdmin):
    list_display = [
        'employee', 'time_off_type', 'year', 'allocated_days',
        'carried_forward_days', 'get_used_days', 'get_available_days'
    ]
    list_filter = ['year', 'time_off_type', 'employee__department']
    search_fields = ['employee__employee_id', 'employee__user__first_name']
    raw_id_fields = ['employee', 'allocated_by']
    
    def get_used_days(self, obj):
        return obj.used_days
    get_used_days.short_description = 'Used'

    def get_available_days(self, obj):
        return obj.available_days
    get_available_days.short_description = 'Available'


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'employee', 'time_off_type', 'start_date', 'end_date',
        'number_of_days', 'status_badge', 'created_at'
    ]
    list_filter = ['status', 'time_off_type', 'employee__department', 'created_at']
    search_fields = ['employee__employee_id', 'employee__user__first_name']
    raw_id_fields = ['employee', 'manager_approved_by', 'hr_approved_by']
    readonly_fields = [
        'manager_approved_at', 'hr_approved_at', 'created_at', 'updated_at'
    ]
    date_hierarchy = 'start_date'

    def status_badge(self, obj):
        colors = {
            'draft': '#6c757d',
            'pending': '#ffc107',
            'manager_approved': '#17a2b8',
            'approved': '#28a745',
            'manager_refused': '#dc3545',
            'hr_refused': '#dc3545',
            'cancelled': '#6c757d',
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 8px; '
            'border-radius: 3px; font-size: 11px;">{}</span>',
            colors.get(obj.status, '#6c757d'),
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'


@admin.register(LeaveRequestLog)
class LeaveRequestLogAdmin(admin.ModelAdmin):
    list_display = ['leave_request', 'action', 'old_status', 'new_status', 'performed_by', 'created_at']
    list_filter = ['action', 'created_at']
    search_fields = ['leave_request__employee__employee_id']
    raw_id_fields = ['leave_request', 'performed_by']
    readonly_fields = ['created_at']