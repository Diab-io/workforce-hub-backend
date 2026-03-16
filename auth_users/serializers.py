from rest_framework import serializers
from django.contrib.auth import get_user_model
from auth_users.models import Permission, Role, UserRole, UserPermission


User = get_user_model()

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)

    class Meta:
        model = User
        fields = ["id",
                  "email",
                  "first_name",
                  "last_name",
                  "password",
                  "is_active",
                  "date_joined",
                ]

    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data.get("email"),
            password=validated_data["password"],
            first_name=validated_data.get("first_name"),
            last_name=validated_data.get("last_name")
        )
        return user


class UsersSerializer(serializers.ModelSerializer):
    roles = serializers.SlugRelatedField(
        many=True,
        read_only=True,
        slug_field="role__name",
    )
    name = serializers.CharField(required=False)
    is_employee = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "name",
            "password",
            "roles",
            "is_active",
            "is_employee",
            "date_joined"
        ]
        extra_kwargs = {
            'date_joined': {'read_only': True},
            'is_active': {'read_only': True},
            'password': {
                'write_only': True,
                'allow_blank': True,
                'required': False
            },
        }
    
    def get_is_employee(self, obj):
        return hasattr(obj, 'employee_profile') and obj.employee_profile is not None

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['name'] = f"{instance.first_name} {instance.last_name}".strip()
        return data

    def create(self, validated_data):
        """Split name and create user"""
        name = validated_data.pop('name', '')
        name_parts = name.split(maxsplit=1)
        validated_data['first_name'] = name_parts[0] if name_parts else ''
        validated_data['last_name'] = name_parts[1] if len(name_parts) > 1 else ''
        return super().create(validated_data)

    def update(self, instance, validated_data):
        """Split name and update user"""
        if 'name' in validated_data:
            name = validated_data.pop('name')
            name_parts = name.split(maxsplit=1)
            validated_data['first_name'] = name_parts[0] if name_parts else ''
            validated_data['last_name'] = name_parts[1] if len(name_parts) > 1 else ''
        return super().update(instance, validated_data)


    


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ['id', 'codename', 'name']


class RoleSerializer(serializers.ModelSerializer):
    permissions = PermissionSerializer(many=True, read_only=True)
    permission_ids = serializers.PrimaryKeyRelatedField(
        many=True, write_only=True, queryset=Permission.objects.all(), source='permissions'
    )
    users = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = ['id', 'name', 'description', 'permissions', 'permission_ids', 'users']
    
    def get_users(self, role):
        users_qs = User.objects.filter(roles__role=role).distinct()
        return RegisterSerializer(users_qs, many=True).data



class UserRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRole
        fields = ['id', 'user', 'role']


class UserPermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPermission
        fields = ['id', 'user', 'permission']
