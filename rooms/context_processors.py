from django.conf import settings

from .models import Notification


def site(request):
    """
    Dipanggil otomatis untuk setiap template (lihat settings.TEMPLATES).
    Menyediakan:
      - HOME_BANNER           : wallpaper banner Home (diatur di settings.py)
      - unread_count          : jumlah notifikasi belum dibaca (lencana di sidebar)
      - popup_notifications   : maksimal 5 notifikasi belum dibaca milik user yang login
    """
    context = {"HOME_BANNER": settings.HOME_BANNER}
    user = request.user
    if user.is_authenticated:
        unread = Notification.objects.filter(user=user, is_read=False)
        context["unread_count"] = unread.count()
        context["popup_notifications"] = list(unread[:5])
    return context
