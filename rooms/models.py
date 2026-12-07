"""
Model data Tepatin.

Relasi singkat:
  Room 1──* Membership *──1 User      (siapa saja anggota room)
  Room 1──* Availability *──1 User    (tanggal yang dipilih tiap anggota)
  Room 1──* Meeting                   (keputusan admin: approved / cancelled)
  User 1──* Notification              (pop-up notifikasi)
"""
import secrets

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

User = settings.AUTH_USER_MODEL


class Room(models.Model):
    """Satu circle/UKM/ekskul. Admin = pembuat room. Anggota masuk lewat token 6 digit."""

    name = models.CharField("Nama room", max_length=60)
    description = models.CharField("Tujuan (opsional)", max_length=140, blank=True)
    token = models.CharField(max_length=6, unique=True, editable=False)
    admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name="admin_rooms")
    # Batas kuorum: tanggal "cukup" jika persentase member yang hadir >= angka ini.
    quorum_percent = models.PositiveSmallIntegerField(
        "Minimal member hadir (%)",
        default=50,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Token dibuat otomatis saat room pertama kali disimpan.
        if not self.token:
            self.token = self._unique_token()
        super().save(*args, **kwargs)

    @staticmethod
    def _unique_token():
        """Token acak 6 digit (100000-999999) yang belum dipakai room lain."""
        while True:
            token = str(secrets.randbelow(900_000) + 100_000)  # secrets = acak yang aman
            if not Room.objects.filter(token=token).exists():
                return token

    def needed(self, total_members):
        """Jumlah minimal member yang harus hadir (dibulatkan ke atas, tanpa float)."""
        return -(-self.quorum_percent * total_members // 100)

    def is_quorum(self, available, total_members):
        """True jika jumlah member yang hadir sudah memenuhi kuorum."""
        return total_members > 0 and available >= self.needed(total_members)


class Membership(models.Model):
    """Keanggotaan user di sebuah room (admin juga otomatis anggota)."""

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Satu user tidak boleh bergabung dua kali ke room yang sama.
            models.UniqueConstraint(fields=["room", "user"], name="uniq_membership"),
        ]


class Availability(models.Model):
    """Satu baris = 'user ini BISA hadir di tanggal ini pada room ini'."""

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="availabilities")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="availabilities")
    date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["room", "user", "date"], name="uniq_availability"),
        ]
        # Index agar "hitung orang per tanggal di room X" cepat.
        indexes = [models.Index(fields=["room", "date"], name="avail_room_date_idx")]


class Meeting(models.Model):
    """Keputusan admin untuk sebuah tanggal. Tanggal tanpa baris Meeting = belum diputuskan."""

    class Status(models.TextChoices):
        APPROVED = "approved", "Disetujui"
        CANCELLED = "cancelled", "Dibatalkan"

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="meetings")
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices)
    decided_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["room", "date"], name="uniq_meeting_per_day"),
        ]


class Notification(models.Model):
    """Pop-up notifikasi di dalam aplikasi (pelengkap email)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read"], name="notif_user_read_idx")]
