from django.db.models.signals import post_save
from django.dispatch import receiver
from employee_management.models import EmployeeOnboarding, EmployeeOnboardingChecklist


@receiver(post_save, sender=EmployeeOnboardingChecklist)
def update_onboarding_status(sender, instance, **kwargs):
    onboarding = instance.employee_onboarding
    all_completed = not onboarding.checklists.filter(completed=False).exists()

    if all_completed != onboarding.onboarding_completed:
        onboarding.onboarding_completed = all_completed
        onboarding.save(update_fields=['onboarding_completed'])
