from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Profile

MAX_AVATAR_MB = 2


class RegisterForm(UserCreationForm):
    """Form daftar bawaan Django + email (wajib, karena notifikasi dikirim lewat email)."""

    email = forms.EmailField(
        required=True, help_text="Dipakai untuk menerima notifikasi kegiatan."
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        # Satu email = satu akun, supaya notifikasi tidak bercabang.
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email ini sudah dipakai akun lain.")
        return email


class ProfileSettingsForm(forms.ModelForm):
    """Form 'Account Settings' di Dashboard: foto profil + saklar notifikasi email."""

    class Meta:
        model = Profile
        fields = ("avatar", "email_notifications")
        labels = {"avatar": "Foto profil"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Di hosting tanpa disk permanen (mis. Vercel) unggah foto dimatikan: field dibuang dari form.
        if not settings.AVATAR_UPLOAD_ENABLED:
            del self.fields["avatar"]

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        # `avatar` bisa False (kotak "hapus" dicentang) atau None; hanya cek file baru.
        size = getattr(avatar, "size", 0)
        if size > MAX_AVATAR_MB * 1024 * 1024:
            raise forms.ValidationError(f"Ukuran foto maksimal {MAX_AVATAR_MB} MB.")
        return avatar
