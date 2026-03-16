from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.utils.translation import gettext_lazy as _


class CustomUserManager(BaseUserManager):
    def _create_user(self, email, password, **extra_fields):
        # Normalize the domain part of the email
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self._create_user(email, password, **extra_fields)

    def get_by_natural_key(self, username):
        """
        Normalize email before lookup so that varying case in the domain
        doesn’t block authentication.
        """
        email = self.normalize_email(username)
        return self.get(**{self.model.USERNAME_FIELD: email})


class Permission(models.Model):
    """
    Custom permission object. Use a stable codename (like 'employee.view', 'payroll.process').
    """
    codename = models.CharField(max_length=150, unique=True)
    name = models.CharField(max_length=255)

    class Meta:
        ordering = ['codename']
    
    def __str__(self):
        return f"{self.codename} — {self.name}"

class User(AbstractUser):
    username = None
    email = models.EmailField(_("email address"), blank=False, unique=True, null=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = CustomUserManager()

    class Meta:
        db_table = "res_users"
    
    def get_permissions(self):
        """
        Returns a set of permission codenames from:
        - roles
        - direct user permissions
        """
        role_permissions = Permission.objects.filter(
            roles__users__user=self
        ).values_list("codename", flat=True)

        direct_permissions = Permission.objects.filter(
            permission_users__user=self
        ).values_list("codename", flat=True)

        return sorted(set(role_permissions) | set(direct_permissions))

class Role(models.Model):
    """
    Role with many-to-many to Permission
    """
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(Permission, blank=True, related_name='roles')

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

class UserRole(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='roles')
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='users')

    class Meta:
        unique_together = ('user', 'role')

    def __str__(self):
        return f"{self.user} -> {self.role}"

class UserPermission(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='no_role_permissions')
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name='permission_users')

    class Meta:
        unique_together = ('user', 'permission')

    def __str__(self):
        return f"{self.user} -> {self.permission.codename}"

