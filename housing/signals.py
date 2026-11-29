from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_residence(sender, instance, created, **kwargs):
    """Har bir talaba uchun turar joy kartasi avtomatik yaratiladi."""
    if instance.role == "student":
        from .models import Residence

        Residence.objects.get_or_create(student=instance)
