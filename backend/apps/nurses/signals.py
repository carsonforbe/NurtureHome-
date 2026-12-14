from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import User, UserRole


@receiver(post_save, sender=User)
def create_nurse_profile(sender, instance: User, created: bool, **kwargs) -> None:
    """Every nurse account gets a profile that an administrator can verify."""
    if not created or instance.role != UserRole.NURSE:
        return
    from .models import NurseProfile

    NurseProfile.objects.get_or_create(user=instance)
