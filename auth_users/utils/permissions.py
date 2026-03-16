from django.contrib.auth import get_user_model

User = get_user_model()

def user_has_permission(user, codename) -> bool:
    """
    Returns True if user has the permission by:
      - superuser -> True
      - direct user permission
      - any role assigned to the user contains the permission
    """
    if not user or not user.is_authenticated:
        return False
    if getattr(user, 'is_superuser', False):
        return True

    if user.no_role_permissions.filter(permission__codename=codename).exists():
        return True

    if user.roles.filter(role__permissions__codename=codename).exists():
        return True

    return False
