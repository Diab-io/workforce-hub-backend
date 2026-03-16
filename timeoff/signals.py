from django.db.models.signals import pre_save
from django.dispatch import receiver

from .models import LeaveRequest


@receiver(pre_save, sender=LeaveRequest)
def track_status_change(sender, instance, **kwargs):
    """Track status changes before save."""
    if instance.pk:
        try:
            old_instance = LeaveRequest.objects.get(pk=instance.pk)
            instance._old_status = old_instance.status
        except LeaveRequest.DoesNotExist:
            instance._old_status = None
    else:
        instance._old_status = None
