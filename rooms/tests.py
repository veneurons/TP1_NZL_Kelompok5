"""
Tes otomatis. Jalankan:  python manage.py test
Tes memastikan aturan inti tetap benar saat kode diubah di masa depan:
kuorum, hak akses, tanggal terkunci, approval, dan notifikasi.
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Availability, Meeting, Membership, Notification, Room


class RoomTestBase(TestCase):
    def setUp(self):
        # 4 user: admin + 3 member biasa (+ 1 orang luar yang bukan anggota).
        self.admin = User.objects.create_user("admin", "admin@example.com", "pw-12345-x")
        self.bob = User.objects.create_user("bob", "bob@example.com", "pw-12345-x")
        self.cara = User.objects.create_user("cara", "cara@example.com", "pw-12345-x")
        self.dina = User.objects.create_user("dina", "dina@example.com", "pw-12345-x")
        self.outsider = User.objects.create_user("luar", "luar@example.com", "pw-12345-x")

        self.room = Room.objects.create(name="UKM Fotografi", admin=self.admin, quorum_percent=50)
        for user in (self.admin, self.bob, self.cara, self.dina):
            Membership.objects.create(room=self.room, user=user)

        self.day = timezone.localdate() + timedelta(days=5)  # tanggal masa depan untuk dites

    def pick(self, user, *days):
        """Helper: user menyimpan pilihan tanggal lewat endpoint asli."""
        self.client.force_login(user)
        return self.client.post(
            reverse("rooms:availability", args=[self.room.pk]),
            {"y": self.day.year, "m": self.day.month, "dates": [d.isoformat() for d in days]},
        )


class RoomModelTests(RoomTestBase):
    def test_token_is_six_digits_and_unique(self):
        other = Room.objects.create(name="Lain", admin=self.bob)
        self.assertRegex(self.room.token, r"^\d{6}$")
        self.assertNotEqual(self.room.token, other.token)

    def test_quorum_math(self):
        # 50% dari 4 anggota = minimal 2; dari 3 anggota = 1,5 dibulatkan ke atas = 2.
        self.assertEqual(self.room.needed(4), 2)
        self.assertTrue(self.room.is_quorum(2, 4))
        self.assertFalse(self.room.is_quorum(1, 4))
        self.assertEqual(self.room.needed(3), 2)
        self.assertFalse(self.room.is_quorum(0, 0))  # room kosong tidak pernah "cukup"


class AvailabilityTests(RoomTestBase):
    def test_member_can_add_and_remove_dates(self):
        self.pick(self.bob, self.day)
        self.assertTrue(Availability.objects.filter(room=self.room, user=self.bob, date=self.day).exists())
        self.pick(self.bob)  # kirim tanpa tanggal = hapus semua pilihan di bulan itu
        self.assertFalse(Availability.objects.filter(room=self.room, user=self.bob).exists())

    def test_cannot_pick_past_date(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        self.client.force_login(self.bob)
        self.client.post(
            reverse("rooms:availability", args=[self.room.pk]),
            {"y": yesterday.year, "m": yesterday.month, "dates": [yesterday.isoformat()]},
        )
        self.assertFalse(Availability.objects.filter(user=self.bob).exists())

    def test_cannot_change_date_already_decided(self):
        Meeting.objects.create(room=self.room, date=self.day, status=Meeting.Status.APPROVED)
        self.pick(self.bob, self.day)
        self.assertFalse(Availability.objects.filter(user=self.bob, date=self.day).exists())

    def test_non_member_gets_404(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(reverse("rooms:detail", args=[self.room.pk])).status_code, 404)
        self.assertEqual(self.pick(self.outsider, self.day).status_code, 404)

    def test_calendar_page_renders_for_member(self):
        self.pick(self.bob, self.day)
        response = self.client.get(reverse("rooms:detail", args=[self.room.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.room.token)


class ApprovalTests(RoomTestBase):
    def approve_url(self):
        return reverse("rooms:meeting_action", args=[self.room.pk, self.day.isoformat()])

    def test_member_cannot_approve(self):
        self.pick(self.bob, self.day)
        self.pick(self.cara, self.day)
        self.client.force_login(self.bob)
        response = self.client.post(self.approve_url(), {"action": "approve"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Meeting.objects.exists())

    def test_admin_cannot_approve_without_quorum(self):
        self.pick(self.bob, self.day)  # baru 1 dari 4, butuh 2
        self.client.force_login(self.admin)
        self.client.post(self.approve_url(), {"action": "approve"})
        self.assertFalse(Meeting.objects.exists())

    def test_approve_notifies_every_member(self):
        self.pick(self.bob, self.day)
        self.pick(self.cara, self.day)  # 2 dari 4 = kuorum terpenuhi
        self.client.force_login(self.admin)
        # on_commit tidak jalan otomatis di dalam TestCase, jadi dipaksa dieksekusi di sini.
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.approve_url(), {"action": "approve"})
        self.assertEqual(Meeting.objects.get().status, Meeting.Status.APPROVED)
        self.assertEqual(Notification.objects.filter(room=self.room).count(), 4)  # 4 anggota
        self.assertEqual(len(mail.outbox[0].to), 1)
        self.assertEqual(len(mail.outbox), 4)

    def test_cancel_after_approve_notifies_again(self):
        Meeting.objects.create(room=self.room, date=self.day, status=Meeting.Status.APPROVED)
        self.client.force_login(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.approve_url(), {"action": "cancel"})
        self.assertEqual(Meeting.objects.get().status, Meeting.Status.CANCELLED)
        self.assertEqual(Notification.objects.filter(room=self.room).count(), 4)


class DashboardFeatureTests(RoomTestBase):
    def test_approve_from_admin_dropdown(self):
        """Dropdown 'Adakan Kegiatan' memakai URL tanpa tanggal; tanggal datang dari form."""
        self.pick(self.bob, self.day)
        self.pick(self.cara, self.day)
        self.client.force_login(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse("rooms:meeting_select", args=[self.room.pk]),
                {"action": "approve", "day": self.day.isoformat()},
            )
        self.assertEqual(Meeting.objects.get().status, Meeting.Status.APPROVED)

    def test_email_opt_out_still_gets_popup(self):
        """Member yang mematikan saklar email tidak dikirimi email, tapi tetap dapat pop-up."""
        self.bob.profile.email_notifications = False
        self.bob.profile.save()
        self.pick(self.bob, self.day)
        self.pick(self.cara, self.day)
        self.client.force_login(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("rooms:meeting_select", args=[self.room.pk]),
                             {"action": "approve", "day": self.day.isoformat()})
        self.assertEqual(len(mail.outbox), 3)  # 4 anggota - 1 yang opt-out
        self.assertTrue(Notification.objects.filter(user=self.bob).exists())

    def test_invite_link_asks_confirmation_then_joins(self):
        self.client.force_login(self.outsider)
        url = reverse("rooms:join_link", args=[self.room.token])
        self.assertEqual(self.client.get(url).status_code, 200)  # hanya konfirmasi
        self.assertFalse(Membership.objects.filter(room=self.room, user=self.outsider).exists())
        self.client.post(reverse("rooms:join"), {"token": self.room.token})
        self.assertTrue(Membership.objects.filter(room=self.room, user=self.outsider).exists())

    def test_notifications_page_and_mark_all_read(self):
        Notification.objects.create(user=self.bob, room=self.room, message="Halo")
        self.client.force_login(self.bob)
        self.assertContains(self.client.get(reverse("rooms:notifications")), "Halo")
        self.client.post(reverse("rooms:read_notifications"), {"all": "1"})
        self.assertFalse(Notification.objects.filter(user=self.bob, is_read=False).exists())

    def test_dashboard_settings_toggle(self):
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        # Kotak centang yang tidak dikirim = False (perilaku standar HTML).
        self.client.post(reverse("dashboard"), {})
        self.bob.profile.refresh_from_db()
        self.assertFalse(self.bob.profile.email_notifications)


class RoomFlowTests(RoomTestBase):
    def test_create_room_makes_creator_admin_and_member(self):
        self.client.force_login(self.outsider)
        response = self.client.post(reverse("rooms:create"), {"name": "Geng SMP", "description": "Reuni", "quorum_percent": 60})
        room = Room.objects.get(name="Geng SMP")
        self.assertRedirects(response, reverse("rooms:detail", args=[room.pk]))
        self.assertEqual(room.admin, self.outsider)
        self.assertTrue(Membership.objects.filter(room=room, user=self.outsider).exists())

    def test_join_with_token(self):
        self.client.force_login(self.outsider)
        self.client.post(reverse("rooms:join"), {"token": self.room.token})
        self.assertTrue(Membership.objects.filter(room=self.room, user=self.outsider).exists())

    def test_join_with_wrong_token_does_nothing(self):
        self.client.force_login(self.outsider)
        self.client.post(reverse("rooms:join"), {"token": "000000"})
        self.assertFalse(Membership.objects.filter(room=self.room, user=self.outsider).exists())

    def test_login_required(self):
        response = self.client.get(reverse("rooms:list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
