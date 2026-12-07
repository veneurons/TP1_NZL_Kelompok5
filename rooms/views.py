"""
View untuk Home, daftar room, kalender room, pilih tanggal, approval admin,
dan penutupan pop-up notifikasi.

Pola umum: view yang mengubah data hanya menerima POST (@require_POST) dan
dilindungi CSRF; setelah sukses selalu redirect (pola Post/Redirect/Get) agar
refresh browser tidak mengirim ulang form.
"""
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Min, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import JoinForm, RoomForm
from .models import Availability, Meeting, Membership, Room, Notification
from .services import (
    WEEKDAYS,
    build_calendar,
    build_candidates,
    editable_dates,
    month_bounds,
    notify_members,
    parse_month,
    shift_month,
)


# ----------------------------------------------------------------------- helper
def get_member_room(user, pk):
    """Ambil room hanya jika `user` anggotanya; selain itu 404 (tidak membocorkan keberadaan room)."""
    return get_object_or_404(
        Room.objects.filter(memberships__user=user).select_related("admin"), pk=pk
    )


def detail_url(room, year, month):
    """URL kalender room pada bulan tertentu, contoh: /rooms/3/?y=2026&m=12"""
    return f"{reverse('rooms:detail', args=[room.pk])}?y={year}&m={month}"


# ------------------------------------------------------------------------- home
def home(request):
    """Banner + tombol Create room (form muncul di halaman) + form gabung via token."""
    return render(request, "rooms/home.html", {"room_form": RoomForm(), "join_form": JoinForm()})


# ------------------------------------------------------------------ daftar room
@login_required
def room_list(request):
    """Halaman Rooms: semua room milik user dalam bentuk card."""
    today = timezone.localdate()
    my_room_ids = Membership.objects.filter(user=request.user).values("room")
    rooms = (
        Room.objects.filter(pk__in=my_room_ids)
        .select_related("admin")
        .annotate(
            # distinct=True wajib: dua join (memberships & meetings) akan saling melipatgandakan baris.
            member_count=Count("memberships", distinct=True),
            next_meeting=Min(
                "meetings__date",
                filter=Q(meetings__status=Meeting.Status.APPROVED, meetings__date__gte=today),
            ),
        )
        .order_by("-created_at")
    )
    return render(
        request, "rooms/list.html", {"rooms": rooms, "join_form": JoinForm(), "room_form": RoomForm()}
    )


@login_required
@require_POST
def room_create(request):
    """Buat room baru -> jadikan pembuatnya admin + member -> langsung masuk ke kalender."""
    form = RoomForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Nama room wajib diisi dan batas hadir harus 1–100%.")
        return redirect("home")
    with transaction.atomic():  # dua insert ini harus berhasil bersama-sama
        room = form.save(commit=False)
        room.admin = request.user
        room.save()
        Membership.objects.create(room=room, user=request.user)
    messages.success(request, f'Room "{room.name}" dibuat. Bagikan token {room.token} ke anggota.')
    return redirect("rooms:detail", pk=room.pk)


@login_required
@require_POST
def room_join(request):
    """Gabung ke room dengan token 6 digit (seperti kode kelas di Google Classroom)."""
    form = JoinForm(request.POST)
    room = Room.objects.filter(token=form.cleaned_data["token"]).first() if form.is_valid() else None
    if room is None:
        messages.error(request, "Token tidak ditemukan. Cek lagi 6 digit token dari admin room.")
        return redirect("rooms:list")
    # get_or_create: menekan tombol dua kali tidak membuat anggota ganda.
    _, created = Membership.objects.get_or_create(room=room, user=request.user)
    if created:
        messages.success(request, f'Berhasil bergabung ke "{room.name}".')
    return redirect("rooms:detail", pk=room.pk)


@login_required
def room_join_link(request, token):
    """
    Tautan undangan (/rooms/join/<token>/). Menampilkan halaman konfirmasi; bergabung
    baru terjadi saat tombol ditekan (POST), supaya membuka link tidak mengubah data.
    """
    room = get_object_or_404(Room.objects.select_related("admin"), token=token)
    if Membership.objects.filter(room=room, user=request.user).exists():
        return redirect("rooms:detail", pk=room.pk)  # sudah anggota -> langsung ke kalender
    return render(request, "rooms/join_confirm.html", {"room": room})


# ---------------------------------------------------------------------- kalender
@login_required
def room_detail(request, pk):
    """Halaman kalender sebuah room (kalender + daftar kandidat tanggal di kiri, panel samping di kanan)."""
    room = get_member_room(request.user, pk)
    today = timezone.localdate()
    year, month = parse_month(request.GET, today)

    memberships = list(room.memberships.select_related("user__profile").order_by("joined_at"))
    total = len(memberships)
    is_admin = room.admin_id == request.user.id
    candidates = build_candidates(room, today, total)

    context = {
        "room": room,
        "memberships": memberships,
        "total": total,
        "needed": room.needed(total),
        "is_admin": is_admin,
        "weekdays": WEEKDAYS,
        "weeks": build_calendar(room, request.user, year, month, today, total),
        "year": year,
        "month": month,
        "month_date": date(year, month, 1),  # dipakai template untuk menulis "Desember 2026"
        "prev": shift_month(year, month, -1),
        "next": shift_month(year, month, +1),
        "candidates": candidates,
        # Tanggal yang sudah memenuhi kuorum & menunggu admin (isi dropdown "Adakan Kegiatan").
        "ready_dates": [c for c in candidates if c["status"] == "ready"],
        "invite_url": request.build_absolute_uri(reverse("rooms:join_link", args=[room.token])),
        "fixed_meetings": room.meetings.filter(
            status=Meeting.Status.APPROVED, date__gte=today
        ).order_by("date")[:10],
    }
    return render(request, "rooms/detail.html", context)


@login_required
@require_POST
def save_availability(request, pk):
    """
    Simpan pilihan tanggal member untuk SATU bulan.

    Browser mengirim semua checkbox bulan itu sekaligus (nama field: "dates").
    Server membandingkan dengan data lama lalu hanya menambah/menghapus selisihnya.
    Input dibatasi ke `editable_dates` agar tanggal lampau / yang sudah diputuskan
    admin tidak bisa diubah, walau request dimanipulasi.
    """
    room = get_member_room(request.user, pk)
    today = timezone.localdate()
    year, month = parse_month(request.POST, today)
    first, last = month_bounds(year, month)
    allowed = editable_dates(room, year, month, today)

    submitted = set()
    for raw in request.POST.getlist("dates"):
        try:
            submitted.add(date.fromisoformat(raw))
        except ValueError:
            continue  # abaikan teks sampah
    submitted &= allowed

    current = set(
        Availability.objects.filter(room=room, user=request.user, date__range=(first, last))
        .values_list("date", flat=True)
    ) & allowed

    with transaction.atomic():
        Availability.objects.bulk_create(
            [Availability(room=room, user=request.user, date=d) for d in submitted - current],
            ignore_conflicts=True,  # kalau dobel-klik, baris yang sudah ada dilewati
        )
        Availability.objects.filter(
            room=room, user=request.user, date__in=current - submitted
        ).delete()

    messages.success(request, "Ketersediaanmu tersimpan.")
    return redirect(detail_url(room, year, month))


# ----------------------------------------------------------------- aksi admin
@login_required
@require_POST
def meeting_action(request, pk, day=None):
    """Admin: approve ("Adakan Kegiatan") / cancel / reset (buka kembali) sebuah tanggal."""
    room = get_member_room(request.user, pk)
    if room.admin_id != request.user.id:
        raise PermissionDenied  # member biasa tidak boleh memutuskan
    # Tanggal datang dari URL (tombol per baris) atau dari form dropdown "Adakan Kegiatan".
    try:
        chosen = date.fromisoformat(day or request.POST.get("day", ""))
    except ValueError:
        raise Http404("Tanggal tidak valid")

    action = request.POST.get("action")
    back = detail_url(room, chosen.year, chosen.month)
    today = timezone.localdate()

    if action == "approve":
        if chosen < today:
            messages.error(request, "Tanggal yang sudah lewat tidak bisa di-approve.")
            return redirect(back)
        available = Availability.objects.filter(room=room, date=chosen).count()
        if not room.is_quorum(available, room.memberships.count()):
            messages.error(request, "Belum memenuhi batas minimal member yang hadir.")
            return redirect(back)
        with transaction.atomic():
            Meeting.objects.update_or_create(
                room=room, date=chosen, defaults={"status": Meeting.Status.APPROVED}
            )
            # Notifikasi dikirim SETELAH transaksi benar-benar tersimpan (on_commit).
            transaction.on_commit(lambda: notify_members(room, chosen, approved=True))
        messages.success(request, "Tanggal di-approve. Semua member sudah diberi notifikasi.")

    elif action == "cancel":
        previous = Meeting.objects.filter(room=room, date=chosen).values_list("status", flat=True).first()
        with transaction.atomic():
            Meeting.objects.update_or_create(
                room=room, date=chosen, defaults={"status": Meeting.Status.CANCELLED}
            )
            # Member hanya perlu tahu jika tanggal itu SEBELUMNYA sudah fix.
            if previous == Meeting.Status.APPROVED:
                transaction.on_commit(lambda: notify_members(room, chosen, approved=False))
        messages.success(request, "Tanggal dibatalkan.")

    elif action == "reset":
        Meeting.objects.filter(room=room, date=chosen).delete()
        messages.success(request, "Tanggal dibuka kembali untuk dipilih member.")

    else:
        raise Http404("Aksi tidak dikenal")
    return redirect(back)


# --------------------------------------------------------------- notifikasi
@login_required
@require_POST
def read_notifications(request):
    """Tandai sudah dibaca: notifikasi yang sedang tampil di pop-up (ids) atau semuanya (all=1)."""
    unread = Notification.objects.filter(user=request.user, is_read=False)
    if request.POST.get("all"):
        unread.update(is_read=True)
    else:
        ids = [i for i in request.POST.getlist("ids") if i.isdigit()]
        unread.filter(pk__in=ids).update(is_read=True)
    target = request.POST.get("next", "")
    # Cegah open-redirect: hanya boleh kembali ke halaman di situs ini.
    if not url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = reverse("rooms:list")
    return redirect(target)


@login_required
def notification_list(request):
    """Halaman Notifications: 50 notifikasi terbaru (yang belum dibaca ditandai)."""
    items = Notification.objects.filter(user=request.user).select_related("room")[:50]
    return render(request, "rooms/notifications.html", {"items": items})
