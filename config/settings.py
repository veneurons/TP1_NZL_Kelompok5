"""
Pengaturan utama proyek Tepatin.

Prinsip: nilai yang berbeda antara komputer lokal dan server (SECRET_KEY, DEBUG,
host, email) dibaca dari environment variable, sehingga kode yang sama bisa
dipakai di mana saja tanpa diubah dan rahasia tidak masuk ke Git.
"""
import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

# Folder induk proyek (yang berisi manage.py).
BASE_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(path):
    """Baca file .env sederhana (baris KEY=VALUE) ke environment variable.

    Ditulis sendiri (10 baris) supaya tidak perlu library tambahan. Nilai yang
    sudah diset di environment hosting TIDAK ditimpa (setdefault).
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_dotenv(BASE_DIR / ".env")


def env(name, default=""):
    """Ambil environment variable; pakai `default` jika tidak diset."""
    return os.environ.get(name, default)


def env_list(name, default=""):
    """Ambil environment variable berisi daftar dipisah koma -> list string."""
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Keamanan dasar
# ---------------------------------------------------------------------------
# WAJIB diganti di production lewat DJANGO_SECRET_KEY.
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-secret-key-ganti-di-production")
# Default "1" (nyala) agar mudah belajar di lokal. Di server set DJANGO_DEBUG=0.
DEBUG = env("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# Vercel mengisi environment variable VERCEL=1 secara otomatis (saat build maupun runtime).
ON_VERCEL = bool(env("VERCEL"))
if ON_VERCEL:
    ALLOWED_HOSTS += [".vercel.app"]                   # domain bawaan Vercel (production & preview)
    CSRF_TRUSTED_ORIGINS += ["https://*.vercel.app"]   # agar form POST dari domain tsb lolos CSRF
# Di balik proxy HTTPS (Vercel, Render, dll.), Django hanya tahu request-nya HTTPS dari header ini.
# Tanpa ini, request.is_secure() = False, tautan undangan berawalan http://, dan CSRF bisa menolak form.
if ON_VERCEL or env("DJANGO_BEHIND_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------------------
# Aplikasi & middleware
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # App buatan kita:
    "accounts.apps.AccountsConfig",  # profil + register + dashboard
    "rooms.apps.RoomsConfig",        # room, kalender, approval, notifikasi
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # melayani static file di production
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",   # melindungi semua form POST
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],  # folder template bersama (base.html, dll.)
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # Menyuntik banner Home + pop-up notifikasi ke SEMUA template.
                "rooms.context_processors.site",
            ],
        },
    },
]

# ---------------------------------------------------------------------------
# Database: PostgreSQL (bawaan proyek ini).
# Sambungan dibaca dari environment variable / file .env:
#   DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT   (cara umum, untuk komputer lokal)
#   DATABASE_URL=postgres://user:pass@host:5432/nama  (cara praktis di hosting; jika ada, menimpa DB_*)
# Untuk percobaan cepat tanpa PostgreSQL, set DB_ENGINE=sqlite3.
# ---------------------------------------------------------------------------
def postgres_config():
    """Susun pengaturan PostgreSQL dari DATABASE_URL atau dari variabel DB_*."""
    options = {}  # opsi tambahan untuk driver psycopg
    pooled = env("DB_POOLER") == "1"
    url = env("DATABASE_URL")
    if url:
        parsed = urlparse(url)  # contoh: postgresql://user:pass@host:5432/nama?sslmode=require
        config = {
            "NAME": parsed.path.lstrip("/"),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or 5432),
        }
        sslmode = parse_qs(parsed.query).get("sslmode")  # Neon menaruh sslmode di ujung URL
        if sslmode:
            options["sslmode"] = sslmode[0]
        # Host pooler Neon mengandung "-pooler" (PgBouncer) -> aktifkan mode aman pooler otomatis.
        pooled = pooled or "-pooler" in config["HOST"]
    else:
        config = {
            "NAME": env("DB_NAME", "tepatin"),
            "USER": env("DB_USER", "postgres"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "localhost"),
            "PORT": env("DB_PORT", "5432"),
        }
    if env("DB_SSLMODE"):  # database cloud biasanya mewajibkan SSL: DB_SSLMODE=require
        options["sslmode"] = env("DB_SSLMODE")
    if pooled:
        # PgBouncer (mode transaksi) tidak cocok dengan server-side cursor & prepared statement otomatis.
        config["DISABLE_SERVER_SIDE_CURSORS"] = True
        options["prepare_threshold"] = None
    if options:
        config["OPTIONS"] = options
    config["ENGINE"] = "django.db.backends.postgresql"
    # Pakai ulang koneksi (detik) agar tidak membuka koneksi baru tiap request. 0 = tutup tiap request.
    config["CONN_MAX_AGE"] = int(env("DB_CONN_MAX_AGE", "60"))
    return config


if env("DB_ENGINE") == "sqlite3":
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    }
else:
    DATABASES = {"default": postgres_config()}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Autentikasi
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "accounts:login"          # tujuan redirect jika belum login
LOGIN_REDIRECT_URL = "rooms:list"     # tujuan setelah login
LOGOUT_REDIRECT_URL = "home"          # tujuan setelah logout

# ---------------------------------------------------------------------------
# Bahasa & zona waktu (nama bulan/hari tampil dalam Bahasa Indonesia)
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# File static (CSS, gambar banner) & media (foto profil unggahan user)
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # tujuan `collectstatic` saat deployment
MEDIA_URL = "media/"
MEDIA_ROOT = Path(env("DJANGO_MEDIA_ROOT", str(BASE_DIR / "media")))

# Ganti wallpaper banner Home: taruh gambar baru di static/img/ lalu ubah nama di sini.
HOME_BANNER = "img/banner.jpg"

# Unggah foto profil menulis file ke disk (MEDIA_ROOT). Disk Vercel bersifat sementara & hanya-baca,
# jadi di Vercel fitur ini otomatis dimatikan (tampil inisial). Atur manual: AVATAR_UPLOAD_ENABLED=1/0.
AVATAR_UPLOAD_ENABLED = env("AVATAR_UPLOAD_ENABLED", "0" if ON_VERCEL else "1") == "1"

# ---------------------------------------------------------------------------
# Email notifikasi
# Default: email DICETAK di terminal (aman untuk belajar). Di production set
# EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend + kredensial SMTP.
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "Tepatin <no-reply@tepatin.local>")

# ---------------------------------------------------------------------------
# Pengaturan khusus production (aktif hanya saat DEBUG=0)
# ---------------------------------------------------------------------------
if not DEBUG:
    # Cookie sesi & CSRF hanya dikirim lewat HTTPS.
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # WhiteNoise memberi nama file ber-hash + kompresi agar cache browser efisien.
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
