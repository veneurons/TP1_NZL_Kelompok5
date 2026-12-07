from django import forms

from .models import Room


class RoomForm(forms.ModelForm):
    """Form 'Create room': nama, tujuan (opsional), dan batas kuorum (default 50%)."""

    class Meta:
        model = Room
        fields = ("name", "description", "quorum_percent")


class JoinForm(forms.Form):
    """Form gabung room: 6 digit token."""

    token = forms.CharField(min_length=6, max_length=6)

    def clean_token(self):
        token = self.cleaned_data["token"].strip()
        if not token.isdigit():
            raise forms.ValidationError("Token harus 6 digit angka.")
        return token
