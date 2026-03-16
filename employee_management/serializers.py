from rest_framework import serializers
from employee_management.models import (
    Employee, EmployeeOnboarding,
    EmployeeOnboardingChecklist, Asset,
    AssetAssignment, Department)
from django.contrib.auth import get_user_model

User = get_user_model()


class EmployeeOnboardingChecklistSerializer(serializers.ModelSerializer):
    responsible_name = serializers.CharField(source='responsible.name', read_only=True)
    employee_onboarding = serializers.PrimaryKeyRelatedField(
        queryset=EmployeeOnboarding.objects.all(),
        write_only=True
    )

    class Meta:
        model = EmployeeOnboardingChecklist
        fields = [
            'id',
            'activity',
            'scheduled_date',
            'completed',
            'responsible',
            'responsible_name',
            'employee_onboarding',
        ]
    

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # If this serializer is used nested (e.g., during parent onboarding creation),
        # make employee_onboarding optional—we'll set it manually in the parent create()
        if self.context.get('is_nested', False):
            self.fields['employee_onboarding'].required = False


class EmployeeOnboardingSerializer(serializers.ModelSerializer):
    checklists = EmployeeOnboardingChecklistSerializer(many=True, context={'is_nested': True})
    employee_name = serializers.CharField(source='employee.name', read_only=True)
    duration = serializers.ReadOnlyField()

    class Meta:
        model = EmployeeOnboarding
        fields = ['id', 'employee', 'employee_name', 'start_date', 'end_date', 'onboarding_completed', 'duration', 'checklists']
    

    def create(self, validated_data):
        checklists_data = validated_data.pop('checklists')
        onboarding = EmployeeOnboarding.objects.create(**validated_data)
        
        checklist_objects = [
            EmployeeOnboardingChecklist(employee_onboarding=onboarding, **item)
            for item in checklists_data
        ]
        EmployeeOnboardingChecklist.objects.bulk_create(checklist_objects)
        
        return onboarding
    

class AssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Asset
        fields = '__all__'


class AssetAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetAssignment
        fields = ['id', 'employee', 'asset', 'assigned_on', 'returned_on', 'notes']

class AssetAssignmentCreateSerializer(serializers.ModelSerializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all())
    asset = serializers.PrimaryKeyRelatedField(queryset=Asset.objects.all())

    class Meta:
        model = AssetAssignment
        fields = ['id', 'employee', 'asset', 'assigned_on', 'returned_on', 'notes']


class AssetAssignmentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetAssignment
        fields = ['id', 'employee', 'asset', 'assigned_on', 'returned_on', 'notes']
        read_only_fields = ['employee', 'asset']


class DepartmentSerializer(serializers.ModelSerializer):
    employee_count = serializers.IntegerField(read_only=True)
    manager_name = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "manager",
            "manager_name",
            "employee_count",
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']
    
    def get_manager_name(self, obj):
        if obj.manager:
            return obj.manager.name
        return None


class FullEmployeeSerializer(serializers.ModelSerializer):
    user_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), source="user", write_only=True, required=False, allow_null=True,
    )
    asset_assignments = AssetAssignmentSerializer(many=True, read_only=True)
    onboarded = serializers.SerializerMethodField()
    department_name = serializers.CharField(source='department.name', read_only=True)
    line_manager_name = serializers.SerializerMethodField()
    direct_reports_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Employee
        fields = [
            "id",
            "user_id",
            "name",
            "position",
            "phone_number",
            "department",
            "department_name",
            'line_manager', 
            'line_manager_name',
            'direct_reports_count',
            "address",
            "work_location",
            "tax_info",
            "asset_assignments",
            "onboarded",
            "created_at",
        ]

        read_only_fields = ["id", "created_at", "asset_assignments"]
    
    def get_onboarded(self, employee):
        if hasattr(employee, 'employee_onboarding'):
            return employee.employee_onboarding.onboarding_completed
        return False

    def get_line_manager_name(self, obj):
        if obj.line_manager:
            return obj.line_manager.name
        return None

    def get_direct_reports_count(self, obj):
        return obj.direct_reports.filter(is_active=True).count()


class EmployeeSummarySerializer(serializers.ModelSerializer):
    department = serializers.StringRelatedField()
    
    class Meta:
        model = Employee
        fields = [
            "id",
            "name",
            "position",
            "phone_number",
            "department",
            "address",
            "work_location",
            "tax_info",
            "asset_assignments",
            "created_at",
        ]

        read_only_fields = ["id", "created_at"]

