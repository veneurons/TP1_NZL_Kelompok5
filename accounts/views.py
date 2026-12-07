from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from rooms.models import Meeting

from .forms import ProfileSettingsForm, RegisterForm
from .models import Profile


def register(request):
    """Daftar akun baru, lalu langsung login."""
    if request.user.is_authenticated:
        return redirect("rooms:list")
    form = RegisterForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Akun berhasil dibuat. Selamat datang di Tepatin!")
        return redirect("rooms:list")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def dashboard(request):
    """Account Settings (foto, notifikasi email), data akun, dan agenda yang sudah di-approve."""
    # get_or_create: aman untuk akun lama yang belum punya Profile.
    profile, _ = Profile.objects.get_or_create(user=request.user)
    is_post = request.method == "POST"
    form = ProfileSettingsForm(
        request.POST if is_post else None, request.FILES if is_post else None, instance=profile
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Pengaturan akun disimpan.")
        return redirect("dashboard")

    # SATU query untuk semua agenda approved dari semua room milik user,
    # lalu dipisah upcoming/past di Python (tanpa query tambahan).
    today = timezone.localdate()
    agenda = list(
        Meeting.objects.filter(
            room__memberships__user=request.user, status=Meeting.Status.APPROVED
        )
        .select_related("room")
        .order_by("date")
    )
    context = {
        "form": form,
        "upcoming": [m for m in agenda if m.date >= today],
        "past": [m for m in reversed(agenda) if m.date < today],  # terbaru dulu
    }
    return render(request, "accounts/dashboard.html", context)
