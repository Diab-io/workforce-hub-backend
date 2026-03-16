from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    EmployeeViewSet,
    TimeOffTypeViewSet,
    LeaveAllocationViewSet,
    LeaveRequestViewSet,
    LeaveReportViewSet
)

app_name = 'leave_management'

router = DefaultRouter()
router.register(r'employees', EmployeeViewSet, basename='employee')
router.register(r'time-off-types', TimeOffTypeViewSet, basename='timeofftype')
router.register(r'allocations', LeaveAllocationViewSet, basename='allocation')
router.register(r'leave-requests', LeaveRequestViewSet, basename='leaverequest')
router.register(r'reports', LeaveReportViewSet, basename='report')

urlpatterns = [
    path('', include(router.urls)),
]

# URL patterns summary:
# 
# Departments:
#   GET    /api/leave/departments/                    - List departments
#   POST   /api/leave/departments/                    - Create department (HR only)
#   GET    /api/leave/departments/{id}/               - Get department details
#   PUT    /api/leave/departments/{id}/               - Update department (HR only)
#   DELETE /api/leave/departments/{id}/               - Delete department (HR only)
#   GET    /api/leave/departments/{id}/employees/     - Get employees in department
#
# Employees:
#   GET    /api/leave/employees/                      - List employees
#   POST   /api/leave/employees/                      - Create employee (HR only)
#   GET    /api/leave/employees/{id}/                 - Get employee details
#   PUT    /api/leave/employees/{id}/                 - Update employee (HR only)
#   DELETE /api/leave/employees/{id}/                 - Delete employee (HR only)
#   GET    /api/leave/employees/me/                   - Get current user's profile
#   GET    /api/leave/employees/{id}/direct_reports/  - Get employee's direct reports
#   GET    /api/leave/employees/{id}/leave_balance/   - Get employee's leave balance
#
# Time Off Types:
#   GET    /api/leave/time-off-types/                 - List time off types
#   POST   /api/leave/time-off-types/                 - Create type (HR only)
#   GET    /api/leave/time-off-types/{id}/            - Get type details
#   PUT    /api/leave/time-off-types/{id}/            - Update type (HR only)
#   DELETE /api/leave/time-off-types/{id}/            - Delete type (HR only)
#
# Leave Allocations:
#   GET    /api/leave/allocations/                    - List allocations
#   POST   /api/leave/allocations/                    - Create allocation (HR only)
#   GET    /api/leave/allocations/{id}/               - Get allocation details
#   PUT    /api/leave/allocations/{id}/               - Update allocation (HR only)
#   DELETE /api/leave/allocations/{id}/               - Delete allocation (HR only)
#   POST   /api/leave/allocations/bulk_allocate/      - Bulk allocate (HR only)
#   GET    /api/leave/allocations/my_allocations/     - Get current user's allocations
#
# Leave Requests:
#   GET    /api/leave/leave-requests/                 - List leave requests
#   POST   /api/leave/leave-requests/                 - Create leave request
#   GET    /api/leave/leave-requests/{id}/            - Get request details
#   PUT    /api/leave/leave-requests/{id}/            - Update request
#   DELETE /api/leave/leave-requests/{id}/            - Delete request (HR only)
#   GET    /api/leave/leave-requests/my_requests/     - Get current user's requests
#   GET    /api/leave/leave-requests/pending_approval/ - Get pending approvals
#   POST   /api/leave/leave-requests/{id}/submit/     - Submit draft request
#   POST   /api/leave/leave-requests/{id}/approve_manager/ - Manager approval
#   POST   /api/leave/leave-requests/{id}/refuse_manager/  - Manager refusal
#   POST   /api/leave/leave-requests/{id}/approve_hr/      - HR approval
#   POST   /api/leave/leave-requests/{id}/refuse_hr/       - HR refusal
#   POST   /api/leave/leave-requests/{id}/cancel/          - Cancel request
#   GET    /api/leave/leave-requests/{id}/history/         - Get request audit log
#
# Reports:
#   GET    /api/leave/reports/department_summary/     - Department leave summary
#   GET    /api/leave/reports/employee_calendar/      - Calendar view of leaves
#   GET    /api/leave/reports/time_off_summary/       - Time off type usage summary