from django.db.models.signals import post_migrate
from django.dispatch import receiver

from .models import Role, Permission


@receiver(post_migrate)
def create_default_roles_and_permissions(sender, **kwargs):
    """
    Create default roles & permissions after migrations
    """

    permissions = [
        ("employee.view", "View employees"),
        ("employee.create", "Create employees"),
        ("employee.update", "Update employees"),
        ("employee.delete", "Delete employees"),

        ("role.view", "View Roles"),
        ("role.create", "Create Roles"),
        ("role.update", "Update Roles"),
        ("role.delete", "Delete Roles"),

        ("asset.view", "View Assets"),
        ("asset.create", "Create Assets"),
        ("asset.update", "Update Assets"),
        ("asset.delete", "Delete Assets"),

        ("department.view", "View Departments"),
        ("department.create", "Create Departments"),
        ("department.update", "Update Departments"),
        ("department.delete", "Delete Departments"),

        ("timeofftype.view", "View Timeoff Types"),
        ("timeofftype.create", "Create Timeoff Types"),
        ("timeofftype.update", "Update Timeoff Types"),
        ("timeofftype.delete", "Delete Timeoff Types"),

        ("allocation.view", "View Allocations"),
        ("allocation.create", "Create Allocations"),
        ("allocation.update", "Update Allocations"),
        ("allocation.delete", "Delete Allocations"),
        ("allocation.bulk", "Bulk Allocate leaves"),

        ("leave.view", "View leave requests"),
        ("leave.create", "Create leave requests (own)"),
        ("leave.update", "Update leave requests (own)"),
        ("leave.delete", "Delete leave requests"),
        ("leave.approve_manager", "Approve/refuse as line manager"),
        ("leave.approve_hr", "Approve/refuse as HR (final approval)"),
        ("leave.view_all", "View all leave requests (HR)"),
    ]

    permission_objs = {}
    for codename, name in permissions:
        obj, _ = Permission.objects.get_or_create(
            codename=codename,
            defaults={"name": name},
        )
        permission_objs[codename] = obj

    roles = {
        "Admin": [
            "employee.view",
            "employee.create",
            "employee.update",
            "employee.delete",
            "role.view",
            "role.create",
            "role.update",
            "role.delete",
            "asset.view",
            "asset.create",
            "asset.update",
            "asset.delete",
            "department.view",
            "department.create",
            "department.update",
            "department.delete",
            "timeofftype.view",
            "timeofftype.create",
            "timeofftype.update",
            "timeofftype.delete",
            "allocation.view",
            "allocation.create",
            "allocation.update",
            "allocation.delete",
            "allocation.bulk",
            "leave.view",
            "leave.create",
            "leave.update",
            "leave.delete",
            "leave.approve_manager",
            "leave.approve_hr",
            "leave.view_all"

        ],
        "HR Manager": [
            "employee.view",
            "employee.create",
            "employee.update",
            "asset.view",
            "asset.create",
            "asset.update",
            "timeofftype.view",
            "timeofftype.create",
            "timeofftype.update",
            "timeofftype.delete",
            "allocation.view",
            "allocation.create",
            "allocation.update",
            "allocation.delete",
            "allocation.bulk",
            "leave.view",
            "leave.create",
            "leave.update",
            "leave.approve_hr",
            "leave.view_all"
        ],
        "Line Manager": [
            "employee.view",
            "employee.update",
            "employee.create",
            "asset.view",
            "timeofftype.view",
            "allocation.view",
            "leave.view",
            "leave.create",
            "leave.update",
            "leave.approve_manager",
        ],
        "Employees": [
            "employee.view",
            "asset.view",
            "department.view",
            "timeofftype.view",
            "allocation.view",
            "leave.view",
            "leave.create",
            "leave.update",
        ],
    }

    for role_name, perms in roles.items():
        role, _ = Role.objects.get_or_create(
            name=role_name,
            defaults={"description": f"{role_name} role"},
        )
        role.permissions.set([permission_objs[p] for p in perms])
