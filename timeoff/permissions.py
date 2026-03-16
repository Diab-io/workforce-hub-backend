from rest_framework import permissions
from auth_users.permissions import user_has_permission

# ============================================================================
# Object-level permissions for leave-specific business rules
# ============================================================================

class IsOwnerOrHROrManager(permissions.BasePermission):
    """
    Object-level permission for leave request access:
    - Owner can view/edit their own requests
    - Line manager can view/approve requests from their direct reports
    - HR can view/approve all requests
    """
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False
        
        try:
            employee = request.user.employee_profile
        except AttributeError:
            return False

        # Owner can always access their own request
        if obj.employee == employee:
            return True

        # HR permission check
        if user_has_permission(request.user, 'leave.approve_hr'):
            return True

        # Line manager can access their direct reports' requests
        if user_has_permission(request.user, 'leave.approve_manager'):
            return obj.employee.line_manager == employee

        return False


class CanApproveAsManager(permissions.BasePermission):
    """Permission to approve as line manager."""
    message = "You can only approve requests from your direct reports."

    def has_permission(self, request, view):
        return user_has_permission(request.user, 'leave.approve_manager')

    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False
        
        try:
            employee = request.user.employee_profile
        except AttributeError:
            return False

        # Must have manager approval permission
        if not user_has_permission(request.user, 'leave.approve_manager'):
            return False

        # Must be the direct line manager of the requester
        return obj.employee.line_manager == employee


class CanApproveAsHR(permissions.BasePermission):
    """Permission to approve as HR."""
    message = "Only HR personnel can perform final approval."

    def has_permission(self, request, view):
        return user_has_permission(request.user, 'leave.approve_hr')

    def has_object_permission(self, request, view, obj):
        return user_has_permission(request.user, 'leave.approve_hr')


# ============================================================================
# Permission codenames used in this app (for reference/documentation)
# ============================================================================
"""
Leave Management Permission Codenames:

Department:
  - department.view        : View departments
  - department.create      : Create departments
  - department.update      : Update departments
  - department.delete      : Delete departments

Employee:
  - employee.view          : View employees
  - employee.create        : Create employees
  - employee.update        : Update employees
  - employee.delete        : Delete employees

Time Off Types:
  - timeofftype.view       : View time off types
  - timeofftype.create     : Create time off types
  - timeofftype.update     : Update time off types
  - timeofftype.delete     : Delete time off types

Leave Allocations:
  - allocation.view        : View allocations
  - allocation.create      : Create allocations
  - allocation.update      : Update allocations
  - allocation.delete      : Delete allocations
  - allocation.bulk        : Bulk allocate leave

Leave Requests:
  - leave.view             : View leave requests
  - leave.create           : Create leave requests (own)
  - leave.update           : Update leave requests (own)
  - leave.delete           : Delete leave requests
  - leave.approve_manager  : Approve/refuse as line manager
  - leave.approve_hr       : Approve/refuse as HR (final approval)
  - leave.view_all         : View all leave requests (HR)

Reports:
  - report.view            : View leave reports
  - report.export          : Export leave reports
"""