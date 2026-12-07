from django.urls import path

from . import views

app_name = "rooms"

urlpatterns = [
    path("", views.room_list, name="list"),                                   # /rooms/
    path("create/", views.room_create, name="create"),                        # POST
    path("join/", views.room_join, name="join"),                              # POST
    path("join/<str:token>/", views.room_join_link, name="join_link"),        # tautan undangan
    path("notifications/", views.notification_list, name="notifications"),    # riwayat notifikasi
    path("notifications/read/", views.read_notifications, name="read_notifications"),  # POST
    path("<int:pk>/", views.room_detail, name="detail"),                      # kalender room
    path("<int:pk>/availability/", views.save_availability, name="availability"),      # POST
    # Aksi admin. Versi tanpa tanggal di URL dipakai dropdown "Adakan Kegiatan" (tanggal ikut di form).
    path("<int:pk>/meeting/", views.meeting_action, name="meeting_select"),            # POST admin
    path("<int:pk>/meeting/<str:day>/", views.meeting_action, name="meeting_action"),  # POST admin
]
