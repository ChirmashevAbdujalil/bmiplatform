from django.apps import AppConfig


class HousingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "housing"
    verbose_name = "Talabalar turar joyi monitoringi"

    def ready(self):
        from . import signals  # noqa: F401
