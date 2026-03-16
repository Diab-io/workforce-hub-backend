from rest_framework import permissions
from auth_users.utils.permissions import user_has_permission

class HasActionPermission(permissions.BasePermission):
    """
        Permission class that checks the request.user via user_has_permission()
    """

    def has_permission(self, request, view):
        # view may provide permission_required attr (dict or string)
        perm_required = getattr(view, 'permission_required', None)

        # allow if no permission explicitly configured -> fallback to authenticated
        if not perm_required:
            return request.user and request.user.is_authenticated

        # perm_required can be a string (applies to all actions) or dict mapping action->perm
        if isinstance(perm_required, str):
            return user_has_permission(request.user, perm_required)

        # dict case: lookup action-based
        action = getattr(view, 'action', None)
        if action and action in perm_required:
            codename = perm_required[action]
            return user_has_permission(request.user, codename)

        # fallback: if view defines 'default' key
        if isinstance(perm_required, dict) and 'default' in perm_required:
            return user_has_permission(request.user, perm_required['default'])

        # no matching permission rule -> deny
        return False


class PermissionRequiredMixin:
    """
    Mixin to add to viewset. Use together with permission_classes = [HasActionPermission, ...]
    Example:
      permission_required = {
         'list': 'employee.view',
         'retrieve': 'employee.view',
         'create': 'employee.add',
         'update': 'employee.change',
         'partial_update': 'employee.change',
         'destroy': 'employee.delete',
      }
    """
    permission_classes = [HasActionPermission, permissions.IsAuthenticated]
