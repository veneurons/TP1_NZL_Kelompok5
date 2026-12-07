from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .forms import ProfileSettingsForm


class ProfileFormTests(TestCase):
    def test_avatar_field_can_be_disabled(self):
        """Di hosting tanpa disk permanen, field foto dibuang dari form (saklar email tetap ada)."""
        user = User.objects.create_user("u", "u@example.com", "pw-12345-x")
        with override_settings(AVATAR_UPLOAD_ENABLED=False):
            fields = ProfileSettingsForm(instance=user.profile).fields
            self.assertNotIn("avatar", fields)
            self.assertIn("email_notifications", fields)
        with override_settings(AVATAR_UPLOAD_ENABLED=True):
            self.assertIn("avatar", ProfileSettingsForm(instance=user.profile).fields)
