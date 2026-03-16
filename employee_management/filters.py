import django_filters
from django.db.models import Q
from employee_management.models import Employee


class EmployeeFilter(django_filters.FilterSet):
    onboarded = django_filters.BooleanFilter(method='filter_onboarded')
    name = django_filters.CharFilter(method='filter_name')
    department = django_filters.NumberFilter(field_name='department_id')
    is_active = django_filters.BooleanFilter()
    hire_date_from = django_filters.DateFilter(field_name='hire_date', lookup_expr='gte')
    hire_date_to = django_filters.DateFilter(field_name='hire_date', lookup_expr='lte')

    class Meta:
        model = Employee
        fields = ['department', 'is_active']
        # fields = {
        #     'name' : ['icontains'],
        #     'is_active': ['exact']
        # }
    
    def filter_onboarded(self, queryset, name, value):
        if value is True:
            return queryset.filter(employee_onboarding__onboarding_completed=True)
        elif value is False:
            return queryset.filter(
                Q(employee_onboarding__isnull=True) | 
                Q(employee_onboarding__onboarding_completed=False)
            )
        return queryset

    def filter_name(self, queryset, name, value):
        return queryset.filter(
            Q(user__first_name__icontains=value) |
            Q(user__last_name__icontains=value) |
            Q(employee_id__icontains=value)
        )


# class EmployeeFilter(django_filters.FilterSet):
#     """Filter for Employee model."""
#     name = django_filters.CharFilter(method='filter_name')
#     department = django_filters.NumberFilter(field_name='department_id')
#     is_active = django_filters.BooleanFilter()
#     hire_date_from = django_filters.DateFilter(field_name='hire_date', lookup_expr='gte')
#     hire_date_to = django_filters.DateFilter(field_name='hire_date', lookup_expr='lte')

#     class Meta:
#         model = Employee
#         fields = ['department', 'is_active']

#     def filter_name(self, queryset, name, value):
#         return queryset.filter(
#             Q(user__first_name__icontains=value) |
#             Q(user__last_name__icontains=value) |
#             Q(employee_id__icontains=value)
#         )