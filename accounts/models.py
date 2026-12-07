from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Data tambahan user (foto profil). Dibuat otomatis oleh signal saat user baru dibuat."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    # blank=True: foto bersifat opsional; tanpa foto, template menampilkan inisial.
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    # Saklar "Email Notifications": jika dimatikan, user hanya menerima pop-up (tanpa email).
    email_notifications = models.BooleanField("Kirim notifikasi lewat email", default=True)

    def __str__(self):
        return f"Profil {self.user}"
