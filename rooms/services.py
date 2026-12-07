"""
Logika bisnis (di luar view) supaya view tetap pendek dan logika mudah dites.

Isi: navigasi bulan, pembuatan grid kalender (3 query per bulan), dan
pengiriman notifikasi (pop-up + email) ke semua member.
"""
import calendar
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mass_mail
from django.db.models import Count
from django.utils.formats import date_format

from .models import Availability, Meeting, Notification

WEEKDAYS = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]  # minggu mulai hari Senin

# Teks status untuk pembaca layar & tooltip (warna saja tidak cukup untuk aksesibilitas).
STATUS_LABEL = {
    "empty": "Belum ada yang memilih",
    "insufficient": "Belum cukup",
    "ready": "Siap diadakan",  # kuorum terpenuhi, menunggu approval admin
    "approved": "Disetujui",
    "cancelled": "Dibatalkan",
}


# --------------------------------------------------------------------------- bulan
def parse_month(data, today):
    """Ambil (tahun, bulan) dari ?y=&m= ; jika kosong/tidak valid -> bulan ini."""
    try:
        year, month = int(data.get("y")), int(data.get("m"))
        if 2000 <= year <= 2100 and 1 <= month <= 12:
            return year, month
    except (TypeError, ValueError):
        pass
    return today.year, today.month


def shift_month(year, month, delta):
    """Geser bulan sebanyak delta (boleh negatif) dan urus pergantian tahun."""
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def month_bounds(year, month):
    """Tanggal pertama dan terakhir pada bulan tersebut."""
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def editable_dates(room, year, month, today):
    """Tanggal di bulan itu yang BOLEH diubah member: belum lewat & belum diputuskan admin."""
    first, last = month_bounds(year, month)
    locked = set(
        Meeting.objects.filter(room=room, date__range=(first, last)).values_list("date", flat=True)
    )
    days = (first + timedelta(days=i) for i in range(last.day))
    return {d for d in days if d >= today and d not in locked}


# ------------------------------------------------------------------------ kalender
def build_calendar(room, user, year, month, today, total_members):
    """
    Bentuk grid kalender sebulan: list minggu, tiap minggu list 7 sel (None = sel kosong).

    Efisien: hanya 3 query untuk seluruh bulan, berapa pun jumlah member/tanggal:
      1) jumlah member per tanggal (GROUP BY), 2) tanggal pilihan user ini,
      3) keputusan admin (approved/cancelled).
    """
    first, last = month_bounds(year, month)
    counts = dict(
        Availability.objects.filter(room=room, date__range=(first, last))
        .values_list("date")
        .annotate(n=Count("id"))
    )
    mine = set(
        Availability.objects.filter(room=room, user=user, date__range=(first, last))
        .values_list("date", flat=True)
    )
    decided = dict(
        Meeting.objects.filter(room=room, date__range=(first, last)).values_list("date", "status")
    )

    weeks = []
    for week in calendar.Calendar(firstweekday=0).monthdayscalendar(year, month):
        row = []
        for day in week:
            if day == 0:  # 0 = hari milik bulan lain -> sel kosong
                row.append(None)
                continue
            d = date(year, month, day)
            count = counts.get(d, 0)
            # Urutan prioritas status: keputusan admin > kuorum > ada yang memilih > kosong.
            if d in decided:
                status = decided[d]  # "approved" / "cancelled"
            elif count == 0:
                status = "empty"
            elif room.is_quorum(count, total_members):
                status = "ready"
            else:
                status = "insufficient"
            row.append(
                {
                    "date": d,
                    "day": day,
                    "count": count,
                    "status": status,
                    "label": STATUS_LABEL[status],
                    "mine": d in mine,
                    "past": d < today,
                    "today": d == today,
                    "editable": d >= today and d not in decided,
                }
            )
        weeks.append(row)
    return weeks


def build_candidates(room, today, total_members):
    """
    Daftar tanggal mendatang yang sudah dipilih >= 1 orang, beserta statusnya.
    Dipakai untuk daftar "Kandidat tanggal" dan untuk dropdown "Adakan Kegiatan" milik admin.
    Hanya 2 query (jumlah per tanggal + keputusan admin), maksimal 60 baris.
    """
    rows = (
        Availability.objects.filter(room=room, date__gte=today)
        .values("date")
        .annotate(n=Count("id"))
        .order_by("date")[:60]
    )
    decided = dict(room.meetings.filter(date__gte=today).values_list("date", "status"))
    candidates = []
    for row in rows:
        status = decided.get(row["date"])  # "approved" / "cancelled" / None
        if status is None:
            status = "ready" if room.is_quorum(row["n"], total_members) else "insufficient"
        candidates.append(
            {"date": row["date"], "count": row["n"], "status": status, "label": STATUS_LABEL[status]}
        )
    return candidates


# ---------------------------------------------------------------------- notifikasi
def notify_members(room, day, approved):
    """
    Beritahu SEMUA member room: kegiatan di tanggal `day` di-fix-kan / dibatalkan.
    - Pop-up: satu baris Notification per member (bulk_create = 1 query).
    - Email : satu koneksi SMTP untuk semua penerima (send_mass_mail),
              kecuali member yang mematikan "Email Notifications" di Dashboard.
    """
    pretty = date_format(day, "l, j F Y")  # contoh: "Sabtu, 20 Desember 2026"
    if approved:
        message = f'Kegiatan "{room.name}" fix diadakan pada {pretty}.'
    else:
        message = f'Kegiatan "{room.name}" pada {pretty} dibatalkan.'

    users = list(get_user_model().objects.filter(memberships__room=room).select_related("profile"))
    Notification.objects.bulk_create(
        [Notification(user=u, room=room, message=message) for u in users]
    )
    send_mass_mail(
        [
            (
                f"[Tepatin] {room.name}",
                f"Halo {u.username},\n\n{message}\n\nSalam,\nTepatin",
                settings.DEFAULT_FROM_EMAIL,
                [u.email],
            )
            for u in users
            # Kirim email hanya jika user punya email DAN tidak mematikan saklar email di Dashboard.
            if u.email and getattr(getattr(u, "profile", None), "email_notifications", True)
        ],
        fail_silently=True,  # gagal kirim email tidak boleh membuat approval error
    )
