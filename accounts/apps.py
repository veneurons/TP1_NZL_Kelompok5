from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        # Mengimpor signals agar receiver-nya terdaftar saat Django start.
        from . import signals  # noqa: F401
