from employee_management.views import (
    EmployeeViewset, EmployeeOnboardingViewSet, EmployeeOnboardingChecklistViewSet,
    AssetViewset, AssetAssignmentViewSet, DepartmentViewset
)
from rest_framework.routers import DefaultRouter


router = DefaultRouter()
router.register(r'employees', EmployeeViewset, basename='employee')
router.register(r'onboardings', EmployeeOnboardingViewSet, basename='onboarding')
router.register(r'checklists', EmployeeOnboardingChecklistViewSet, basename='checklist')
router.register(r'assets', AssetViewset, basename='asset')
router.register(r'asset_assignments', AssetAssignmentViewSet, basename='asset-assignment')
router.register(r'department', DepartmentViewset, basename='department')
urlpatterns = router.urls
