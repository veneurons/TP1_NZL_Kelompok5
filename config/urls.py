"""Peta URL tingkat atas. Tiap app punya urls.py sendiri agar rapi."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts import views as account_views
from rooms import views as room_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", room_views.home, name="home"),                         # halaman Home
    path("dashboard/", account_views.dashboard, name="dashboard"),  # halaman Dashboard
    path("accounts/", include("accounts.urls")),                    # login/register/logout
    path("rooms/", include("rooms.urls")),                          # daftar room + kalender
]

# Saat DEBUG, Django ikut melayani foto profil unggahan (media).
# Di production, media dilayani oleh web server hosting (lihat README).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
