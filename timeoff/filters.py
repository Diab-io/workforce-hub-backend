import django_filters
from django.db.models import Q
from django.utils import timezone

from .models import (
    LeaveAllocation,
    LeaveRequest
)


class LeaveAllocationFilter(django_filters.FilterSet):
    """Filter for LeaveAllocation model."""
    employee = django_filters.NumberFilter(field_name='employee_id')
    department = django_filters.NumberFilter(field_name='employee__department_id')
    time_off_type = django_filters.NumberFilter(field_name='time_off_type_id')
    year = django_filters.NumberFilter()
    year_from = django_filters.NumberFilter(field_name='year', lookup_expr='gte')
    year_to = django_filters.NumberFilter(field_name='year', lookup_expr='lte')

    class Meta:
        model = LeaveAllocation
        fields = ['employee', 'time_off_type', 'year']


class LeaveRequestFilter(django_filters.FilterSet):
    """Filter for LeaveRequest model."""
    employee = django_filters.NumberFilter(field_name='employee_id')
    department = django_filters.NumberFilter(field_name='employee__department_id')
    time_off_type = django_filters.NumberFilter(field_name='time_off_type_id')
    status = django_filters.ChoiceFilter(choices=LeaveRequest.Status.choices)
    
    # Date filters
    start_date_from = django_filters.DateFilter(field_name='start_date', lookup_expr='gte')
    start_date_to = django_filters.DateFilter(field_name='start_date', lookup_expr='lte')
    end_date_from = django_filters.DateFilter(field_name='end_date', lookup_expr='gte')
    end_date_to = django_filters.DateFilter(field_name='end_date', lookup_expr='lte')
    
    # Year filter
    year = django_filters.NumberFilter(field_name='start_date__year')
    
    # Month filter
    month = django_filters.NumberFilter(field_name='start_date__month')
    
    # Created date filters
    created_from = django_filters.DateTimeFilter(field_name='created_at', lookup_expr='gte')
    created_to = django_filters.DateTimeFilter(field_name='created_at', lookup_expr='lte')
    
    # Pending approval filters
    pending_manager = django_filters.BooleanFilter(method='filter_pending_manager')
    pending_hr = django_filters.BooleanFilter(method='filter_pending_hr')

    class Meta:
        model = LeaveRequest
        fields = ['employee', 'time_off_type', 'status']

    def filter_pending_manager(self, queryset, name, value):
        if value:
            return queryset.filter(status=LeaveRequest.Status.PENDING)
        return queryset

    def filter_pending_hr(self, queryset, name, value):
        if value:
            return queryset.filter(status=LeaveRequest.Status.MANAGER_APPROVED)
        return queryset