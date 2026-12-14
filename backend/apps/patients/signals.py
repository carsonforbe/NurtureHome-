from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import User, UserRole

from .models import ensure_patient_profile


@receiver(post_save, sender=User)
def create_patient_records(sender, instance, created, **kwargs):
    if created and instance.role == UserRole.PATIENT:
        ensure_patient_profile(instance)
