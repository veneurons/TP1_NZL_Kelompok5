# Panduan Kode Tepatin — penjelasan setiap file, koneksi database, CRUD, dan Vercel

Dokumen ini menjelaskan **maksud** (apa yang dilakukan) dan **alasan** (kenapa ditulis begitu) dari kode di setiap folder.
Untuk file yang panjang, baris-baris yang berfungsi sama dijelaskan per kelompok, tetapi tidak ada baris bermakna yang dilewati.

Daftar isi:
0. Peta besar & alur satu request
1. Folder akar: `manage.py`, `requirements.txt`, `.env.example`, `.gitignore`
2. `config/`: `settings.py`, `urls.py`, `wsgi.py`
3. `accounts/`
4. `rooms/`: `models.py`, `services.py`, `forms.py`, `views.py`, `urls.py`, `context_processors.py`, `admin.py`, `tests.py`
5. `templates/`
6. `static/css/style.css`
7. **Koneksi ke database & pgAdmin 4**
8. **Create / Update / Delete & relasi antar tabel**
9. **Deployment di Vercel + Neon**

---

## 0. Peta besar

### 0.1 Siapa bicara dengan siapa

```
Browser ──HTTP──► Django (python manage.py runserver)
                    │  config/urls.py → rooms/urls.py → rooms/views.py
                    │        │                              │
                    │        ▼                              ▼
                    │  services.py (logika)         models.py (ORM)
                    │                                       │  psycopg (driver)
                    ▼                                       ▼
              templates/*.html  ◄─── data ───      PostgreSQL (database "tepatin", port 5432)
                                                            ▲
                                      pgAdmin 4 ────────────┘  (klien lain ke database yang SAMA)
```

- **Django** dan **pgAdmin 4** tidak saling terhubung. Keduanya adalah *dua klien* yang masing-masing terhubung ke **server PostgreSQL** yang sama.
  Karena itu data yang dibuat lewat website langsung terlihat di pgAdmin (setelah di-refresh), dan sebaliknya.
- Data **tidak** disimpan di folder proyek (berbeda dengan SQLite yang berupa satu file). Data berada di folder data PostgreSQL
  (di Windows biasanya `C:\Program Files\PostgreSQL\<versi>\data`), dikelola oleh layanan PostgreSQL.

### 0.2 Pola MVT Django (padanan MVC)

| Bagian | File | Tugas |
|---|---|---|
| **M**odel | `models.py` | mendefinisikan tabel & aturan data |
| **V**iew | `views.py` (+ `services.py`) | menerima request, mengambil/mengubah data, memilih template |
| **T**emplate | `templates/*.html` | membentuk HTML dari data |
| URL | `urls.py` | memetakan alamat ke view |

### 0.3 Alur satu request: admin menekan "Adakan Kegiatan"

1. Browser mengirim `POST /rooms/3/meeting/` berisi `action=approve`, `day=2026-12-12`, dan token CSRF.
2. `config/urls.py` meneruskan awalan `rooms/` ke `rooms/urls.py`, yang mencocokkan `<int:pk>/meeting/` → `views.meeting_action`.
3. Middleware berjalan (sesi → CSRF → autentikasi). Dekorator `@login_required` dan `@require_POST` memeriksa login & metode.
4. `meeting_action` memanggil `get_member_room` (query 1: ambil room jika user anggota), memastikan user = admin, mengurai tanggal.
5. Menghitung hadir (`SELECT COUNT(*) ... rooms_availability`) dan anggota (`SELECT COUNT(*) ... rooms_membership`), lalu `room.is_quorum(...)`.
6. Dalam `transaction.atomic()`: `update_or_create` menulis baris di `rooms_meeting`. Setelah transaksi **commit**, `notify_members` berjalan:
   `bulk_create` ke `rooms_notification` + `send_mass_mail`.
7. View membalas **redirect** (302) ke kalender; browser meminta `GET /rooms/3/?y=2026&m=12`; `room_detail` membangun data dan merender `detail.html`.
8. Context processor `site` menambahkan jumlah notifikasi belum dibaca ke setiap halaman → member lain melihat pop-up.

---

## 1. Folder akar

### `manage.py` — pintu masuk perintah Django
- `#!/usr/bin/env python` — baris "shebang" agar file bisa dijalankan langsung di Linux/macOS. Di Windows diabaikan.
- `import os, sys` — `os` untuk mengatur environment variable, `sys` untuk membaca argumen perintah (`runserver`, `migrate`, ...).
- `def main():` — membungkus logika dalam fungsi agar tidak berjalan saat file hanya di-import.
- `os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")` — memberi tahu Django file pengaturan mana yang dipakai.
  *Alasan:* Django tidak menebak lokasi `settings.py`; `setdefault` berarti "pakai ini kecuali sudah ditentukan dari luar".
  (Vercel juga membaca baris ini untuk menemukan pengaturan kita.)
- `from django.core.management import execute_from_command_line` di dalam `try` — jika Django belum terpasang (virtual environment belum aktif),
  `ImportError` ditangkap dan diganti pesan yang jelas: aktifkan venv lalu `pip install -r requirements.txt`.
- `execute_from_command_line(sys.argv)` — menjalankan perintah yang kamu ketik. `sys.argv` = daftar kata di terminal, mis. `["manage.py", "migrate"]`.
- `if __name__ == "__main__": main()` — hanya jalankan `main()` bila file ini dieksekusi langsung.

### `requirements.txt` — daftar library
- `Django>=5.2,<5.3` — framework; 5.2 adalah versi LTS (dukungan keamanan panjang). Batas `<5.3` mencegah lonjakan versi tak terduga.
- `psycopg[binary]>=3.2` — **driver** yang menjembatani Python ↔ PostgreSQL. `[binary]` membawa komponen C yang sudah dikompilasi, jadi di Windows tidak butuh compiler.
- `Pillow>=10.0` — dibutuhkan Django untuk `ImageField` (memvalidasi foto profil).
- `whitenoise>=6.6` — melayani file CSS dari aplikasi di production.
- `gunicorn>=22.0` — server WSGI untuk hosting yang tidak menjalankannya otomatis (tidak dipakai di Vercel/lokal).
- Baris berawalan `#` adalah komentar.

### `.env.example` — contoh pengaturan rahasia (disalin menjadi `.env`)
- `DJANGO_SECRET_KEY` — kunci untuk menandatangani sesi/cookie. Jika bocor, sesi bisa dipalsukan, karena itu tidak ditulis di kode.
- `DJANGO_DEBUG` — `1` memunculkan halaman error rinci (hanya untuk belajar); `0` untuk production.
- `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` — domain yang diizinkan melayani/mengirim form.
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` — alamat dan kredensial PostgreSQL (dibahas di Bagian 7).
- `DATABASE_URL` (komentar) — satu string berisi semua info DB; dipakai hosting/Neon.
- `EMAIL_*` — akun SMTP untuk mengirim email notifikasi. `EMAIL_HOST_PASSWORD` harus *App Password* Google, bukan password Gmail.

### `.gitignore` — daftar yang tidak boleh masuk Git
`env/`, `.venv/` (library hasil instal, besar dan bisa dibuat ulang), `__pycache__/` `*.pyc` (cache Python), `db.sqlite3` `media/` `staticfiles/`
(data/hasil build), `.env` `.env.local` (**rahasia**), `.vercel/` (folder lokal Vercel CLI), `.vscode/` `.idea/` `.DS_Store` (sisa editor/OS).

---

## 2. `config/` — pengaturan proyek

### 2.1 `config/settings.py`
**Bagian pembuka**
- Docstring `"""..."""` — penjelasan file. Prinsipnya: nilai yang berbeda antara lokal dan server dibaca dari environment variable.
- `import os`, `from pathlib import Path` — `os.environ` untuk variabel lingkungan; `Path` untuk jalur file yang aman di Windows/Linux.
- `from urllib.parse import parse_qs, unquote, urlparse` — alat bawaan Python untuk membongkar `DATABASE_URL`.
- `BASE_DIR = Path(__file__).resolve().parent.parent` — folder induk proyek (tempat `manage.py`). `__file__` = file ini; `.parent` naik satu folder (`config`), `.parent` lagi (`tepatin`).
  Semua jalur lain dibuat relatif ke sini agar proyek bisa dipindah folder.

**`load_dotenv(path)`** — pembaca `.env` buatan sendiri (supaya tidak perlu library tambahan)
- `if not path.exists(): return` — tidak ada `.env` (mis. di Vercel) = tidak apa-apa.
- `for line in path.read_text(...).splitlines():` — baca per baris.
- `line = line.strip()`; `if line and not line.startswith("#") and "=" in line` — lewati baris kosong, komentar, dan baris tanpa `=`.
- `key, _, value = line.partition("=")` — pisah di tanda `=` **pertama** (nilai boleh mengandung `=`).
- `os.environ.setdefault(key.strip(), value.strip().strip("\"'"))` — simpan ke environment; `strip("\"'")` membuang tanda kutip pembungkus.
  `setdefault` = **tidak menimpa** variabel yang sudah ditentukan hosting (variabel server menang atas file).
- `load_dotenv(BASE_DIR / ".env")` — dipanggil sekali saat settings dimuat.
- `def env(name, default="")` — pendek untuk `os.environ.get`; `def env_list(...)` — mengubah `"a,b"` menjadi `["a", "b"]`.

**Keamanan dasar**
- `SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-...")` — nilai bawaan hanya untuk lokal.
- `DEBUG = env("DJANGO_DEBUG", "1") == "1"` — string `"1"` dibandingkan menjadi `True/False`. Bawaan `1` agar mudah belajar; server wajib `0`.
- `ALLOWED_HOSTS` — daftar domain yang boleh melayani; melindungi dari serangan header Host.
- `CSRF_TRUSTED_ORIGINS` — origin HTTPS tepercaya untuk form POST.
- `ON_VERCEL = bool(env("VERCEL"))` — Vercel mengisi `VERCEL=1` sendiri; jadi kode tahu sedang berjalan di Vercel.
- Blok `if ON_VERCEL:` — menambah `.vercel.app` ke host dan `https://*.vercel.app` ke origin CSRF (tanda bintang = semua subdomain).
- `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` — Vercel menerima HTTPS lalu meneruskan ke Django lewat HTTP biasa sambil menambah header
  `X-Forwarded-Proto: https`. Baris ini membuat Django percaya header itu. Tanpa ini: `request.is_secure()` salah, tautan undangan berawalan `http://`, dan pemeriksaan CSRF bisa gagal.

**Aplikasi & middleware**
- `INSTALLED_APPS` — daftar "modul" yang aktif. Bawaan Django: `admin` (panel admin), `auth` (user/login), `contenttypes` (dipakai admin & izin),
  `sessions` (status login), `messages` (pesan flash), `staticfiles` (CSS). Lalu app kita: `accounts.apps.AccountsConfig`, `rooms.apps.RoomsConfig`
  (menunjuk kelas konfigurasi agar `ready()` pada accounts — pendaftaran signal — dijalankan).
- `MIDDLEWARE` — rantai pemroses setiap request, berurutan dari atas ke bawah (dan balik saat respons):
  `SecurityMiddleware` (header keamanan), `WhiteNoiseMiddleware` (melayani file static; harus tepat di bawah Security), `SessionMiddleware` (membaca cookie sesi),
  `CommonMiddleware` (normalisasi URL), `CsrfViewMiddleware` (menolak POST tanpa token CSRF), `AuthenticationMiddleware` (mengisi `request.user`),
  `MessageMiddleware` (pesan flash), `XFrameOptionsMiddleware` (mencegah situs ditanam di iframe orang lain / clickjacking).
- `ROOT_URLCONF = "config.urls"` — file peta URL utama. `WSGI_APPLICATION = "config.wsgi.application"` — objek yang dipanggil server web
  (juga yang dicari Vercel).

**`TEMPLATES`**
- `BACKEND` — mesin template bawaan Django. `DIRS: [BASE_DIR / "templates"]` — folder template bersama. `APP_DIRS: True` — juga cari `templates/` di dalam tiap app.
- `context_processors` — fungsi yang hasilnya otomatis tersedia di semua template: `request` (objek request), `auth` (variabel `user`),
  `messages` (pesan flash), dan **`rooms.context_processors.site`** buatan kita (banner, lencana & pop-up notifikasi).

**Database** — ditulis penuh di Bagian 7.2.

**Sisanya**
- `DEFAULT_AUTO_FIELD = BigAutoField` — kolom `id` otomatis bertipe bilangan besar (tidak kehabisan nomor).
- `AUTH_PASSWORD_VALIDATORS` — empat aturan sandi: tidak mirip username, minimal 8 karakter, bukan sandi umum, tidak seluruhnya angka.
- `LOGIN_URL = "accounts:login"` — tujuan redirect jika membuka halaman `@login_required` saat belum login; `LOGIN_REDIRECT_URL = "rooms:list"` — setelah login;
  `LOGOUT_REDIRECT_URL = "home"` — setelah logout. Nilai memakai **nama** URL, bukan alamat, supaya tetap benar jika alamat diubah.
- `LANGUAGE_CODE = "id"`, `TIME_ZONE = "Asia/Jakarta"`, `USE_I18N = True` — nama bulan/hari berbahasa Indonesia; `USE_TZ = True` — waktu disimpan di database dalam UTC dan ditampilkan sesuai zona.
- `STATIC_URL`, `STATICFILES_DIRS` (folder `static/` milik kita), `STATIC_ROOT` (tujuan `collectstatic`, yang dikumpulkan untuk production),
  `MEDIA_URL`/`MEDIA_ROOT` (unggahan user, mis. foto profil).
- `HOME_BANNER` — nama file wallpaper Home di `static/`.
- `AVATAR_UPLOAD_ENABLED` — saklar unggah foto; otomatis `0` di Vercel karena disk Vercel sementara/hanya-baca.
- `EMAIL_BACKEND` bawaan **console** — email dicetak di terminal (aman untuk belajar). Production mengisi `smtp`. `EMAIL_PORT = int(...)` — env selalu string, port harus angka.
  `EMAIL_USE_TLS = True` — sambungan SMTP dienkripsi.
- `if not DEBUG:` — `SESSION_COOKIE_SECURE`/`CSRF_COOKIE_SECURE` (cookie hanya lewat HTTPS) dan `STORAGES` dengan WhiteNoise `CompressedManifestStaticFilesStorage`
  (nama file CSS diberi hash + dikompres, agar cache browser efisien dan otomatis diperbarui saat CSS berubah).

### 2.2 `config/urls.py`
- `urlpatterns = [...]` — daftar aturan; Django mencocokkan dari atas ke bawah.
- `path("admin/", admin.site.urls)` — panel admin bawaan (`/admin/`).
- `path("", room_views.home, name="home")` — alamat kosong (`/`) → fungsi `home`. `name="home"` dipakai `{% url 'home' %}` di template.
- `path("dashboard/", account_views.dashboard, name="dashboard")` — Dashboard di akar, bukan di `/accounts/`, sesuai rancangan navbar.
- `path("accounts/", include("accounts.urls"))` dan `path("rooms/", include("rooms.urls"))` — "delegasi": semua alamat berawalan itu diurus file `urls.py` milik app masing-masing.
- `if settings.DEBUG: urlpatterns += static(...)` — hanya saat belajar, Django ikut melayani foto unggahan. Di production itu tugas web server/penyimpanan luar.

### 2.3 `config/wsgi.py`
- `os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")` — sama seperti `manage.py`.
- `application = get_wsgi_application()` — membuat objek aplikasi sesuai standar **WSGI** (kontrak antara server web dan Python).
  Gunicorn, PythonAnywhere, dan Vercel memanggil `application` ini untuk setiap request.

---

## 3. `accounts/` — akun, profil, Dashboard

### `accounts/apps.py`
- `class AccountsConfig(AppConfig)` — konfigurasi app. `name = "accounts"` = nama folder.
- `def ready(self): from . import signals` — Django memanggil `ready()` saat start. Mengimpor `signals` di sini **mendaftarkan** receiver-nya.
  Tanpa impor ini, kode di `signals.py` tidak pernah dibaca dan profil tidak otomatis dibuat. (`# noqa` = pengecek gaya jangan protes "impor tidak dipakai".)

### `accounts/models.py` — tabel `accounts_profile`
- `user = OneToOneField(settings.AUTH_USER_MODEL, on_delete=CASCADE, related_name="profile")` —
  **one-to-one**: tiap user punya paling banyak satu profil. Di database: kolom `user_id` dengan batasan UNIQUE + foreign key ke `auth_user`.
  `AUTH_USER_MODEL` (teks `"auth.User"`) dipakai alih-alih mengimpor `User` agar kode tetap benar jika suatu hari memakai model user kustom.
  `on_delete=CASCADE` = bila user dihapus, profilnya ikut terhapus (Bagian 8). `related_name="profile"` = dari user bisa memakai `user.profile`.
- `avatar = ImageField(upload_to="avatars/", blank=True)` — kolom teks berisi **jalur** file (mis. `avatars/foto.jpg`); filenya sendiri disimpan di `MEDIA_ROOT/avatars/`.
  `blank=True` = boleh kosong (tanpa foto → tampil inisial).
- `email_notifications = BooleanField(default=True)` — saklar email; default menyala.
- `__str__` — teks yang tampil di panel admin.

### `accounts/signals.py`
- `@receiver(post_save, sender=settings.AUTH_USER_MODEL)` — "setiap kali sebuah User **selesai disimpan**, panggil fungsi ini".
- `def create_profile(sender, instance, created, **kwargs)` — `instance` = user yang disimpan, `created` = `True` hanya saat baris baru (bukan update).
- `if created: Profile.objects.create(user=instance)` — buat profil kosong. *Alasan:* register, `createsuperuser`, dan admin semuanya otomatis mendapat profil tanpa kode tambahan di tiap tempat.

### `accounts/forms.py`
- `MAX_AVATAR_MB = 2` — batas ukuran foto.
- `class RegisterForm(UserCreationForm)` — turunan form daftar bawaan (sudah menangani username, dua kolom sandi, validasi sandi, dan *hashing*).
  `email = EmailField(required=True, help_text=...)` — menambah email wajib (dipakai untuk notifikasi).
  `class Meta(UserCreationForm.Meta): model = User; fields = ("username", "email")` — urutan kolom yang tampil.
- `clean_email` — hook validasi untuk kolom `email`: `.strip().lower()` merapikan; `User.objects.filter(email__iexact=email).exists()` mencari email sama tanpa peduli huruf besar-kecil
  (query `SELECT ... WHERE UPPER(email) = UPPER(...)`); jika ada → `ValidationError`. *Alasan:* satu email = satu akun.
- `class ProfileSettingsForm(ModelForm)` — form otomatis dari model `Profile`, hanya dua kolom: `avatar` dan `email_notifications`.
- `__init__`: `if not settings.AVATAR_UPLOAD_ENABLED: del self.fields["avatar"]` — di hosting tanpa disk permanen, field foto dibuang dari form.
- `clean_avatar`: `size = getattr(avatar, "size", 0)` — `avatar` bisa `None`/`False` (kotak "hapus" dicentang) yang tidak punya `size`, jadi memakai `getattr` dengan nilai bawaan 0.
  Jika lebih dari 2 MB → `ValidationError`. Pillow juga otomatis menolak file yang bukan gambar.

### `accounts/views.py`
- `register(request)`:
  - `if request.user.is_authenticated: return redirect("rooms:list")` — yang sudah login tidak perlu daftar lagi.
  - `form = RegisterForm(request.POST if request.method == "POST" else None)` — saat GET form kosong; saat POST form terisi data kiriman.
  - `if request.method == "POST" and form.is_valid()` — semua validasi dijalankan di sini. `form.save()` → `INSERT INTO auth_user` (sandi tersimpan sebagai hash, bukan teks asli) dan signal membuat profil.
  - `login(request, user)` — langsung masuk (sesi dibuat di tabel `django_session`). `messages.success(...)` — pesan flash. `redirect("rooms:list")` — pola **Post/Redirect/Get**: refresh browser tidak mengirim ulang form.
  - Jika tidak valid → `render(...)` ulang form beserta pesan errornya.
- `dashboard(request)` dengan `@login_required` — halaman hanya untuk yang sudah login.
  - `Profile.objects.get_or_create(user=request.user)` — ambil profil, atau buat bila akun lama belum punya.
  - `ProfileSettingsForm(request.POST ..., request.FILES ..., instance=profile)` — `instance` = edit baris yang ada (UPDATE), bukan membuat baru; `request.FILES` membawa file unggahan.
  - Query agenda: `Meeting.objects.filter(room__memberships__user=request.user, status=APPROVED).select_related("room").order_by("date")` —
    garis bawah ganda `__` = "ikuti relasi": Meeting → room → memberships → user. SQL-nya JOIN tiga tabel. `select_related("room")` mengambil data room dalam query yang sama (menghindari query tambahan per baris — masalah "N+1").
  - `list(...)` memaksa query berjalan **sekali**; pemisahan upcoming/past dilakukan di Python tanpa query lagi.
  - `reversed(agenda)` untuk `past` — agenda lampau terbaru ditampilkan lebih dulu.

### `accounts/urls.py`
- `app_name = "accounts"` — namespace: nama URL ditulis `accounts:login`, tidak bentrok dengan app lain.
- `LoginView.as_view(template_name=..., redirect_authenticated_user=True)` — view login **bawaan** Django; kita hanya menyediakan template dan aturan "yang sudah login diarahkan pergi".
- `LogoutView` — hanya menerima POST (aman dari logout paksa lewat link).

### `accounts/admin.py` — `admin.site.register(Profile)` menampilkan tabel profil di `/admin/`.
### `accounts/tests.py` — satu tes: field `avatar` hilang saat `AVATAR_UPLOAD_ENABLED=False` dan ada saat `True` (`override_settings` mengubah pengaturan hanya selama tes).

---

## 4. `rooms/` — inti aplikasi

### 4.1 `rooms/models.py` — lima tabel

Pengantar: setiap `class X(models.Model)` menjadi satu tabel `rooms_x`; setiap atribut `models.Field` menjadi satu kolom; Django menambah kolom `id` otomatis.

**Pembuka:** `import secrets` (pembuat angka acak yang aman untuk token), `MinValueValidator/MaxValueValidator` (batas 1–100), `User = settings.AUTH_USER_MODEL` (alias teks `"auth.User"`).

**`class Room` → tabel `rooms_room`**
- `name = CharField("Nama room", max_length=60)` — `VARCHAR(60)`; argumen pertama = label di form.
- `description = CharField(..., max_length=140, blank=True)` — tujuan room, boleh kosong.
- `token = CharField(max_length=6, unique=True, editable=False)` — `unique=True` = database menolak token kembar (index UNIQUE); `editable=False` = tidak muncul di form.
- `admin = ForeignKey(User, on_delete=CASCADE, related_name="admin_rooms")` — kolom `admin_id` berisi id user. **Foreign key** = hubungan "banyak room ke satu user". `related_name` = dari user: `user.admin_rooms.all()`.
- `quorum_percent = PositiveSmallIntegerField(default=50, validators=[1..100])` — batas kuorum per room.
- `created_at = DateTimeField(auto_now_add=True)` — diisi otomatis saat baris dibuat.
- `save()` — ditimpa: `if not self.token: self.token = self._unique_token()` lalu `super().save(...)`. Token dibuat otomatis hanya saat belum ada.
- `_unique_token()` (`@staticmethod`) — `while True:` ulangi sampai ketemu token yang belum dipakai: `secrets.randbelow(900_000) + 100_000` menghasilkan 100000–999999 (selalu 6 digit);
  `Room.objects.filter(token=token).exists()` — `SELECT 1 ... LIMIT 1`. Kolom UNIQUE tetap jadi pengaman terakhir jika dua orang membuat room bersamaan.
- `needed(total)` — `-(-self.quorum_percent * total // 100)` = **pembulatan ke atas tanpa desimal** (trik: bagi lantai angka negatif lalu balik tanda). Contoh 50% dari 3 = 2.
- `is_quorum(available, total)` — `total > 0 and available >= self.needed(total)`; room tanpa anggota tidak pernah "cukup".

**`class Membership` → `rooms_membership`** (tabel penghubung user ↔ room, hubungan many-to-many)
- `room = ForeignKey(Room, CASCADE, related_name="memberships")`, `user = ForeignKey(User, CASCADE, related_name="memberships")`, `joined_at = auto_now_add`.
- `UniqueConstraint(fields=["room","user"], name="uniq_membership")` — pasangan (room, user) tidak boleh dobel → tidak bisa gabung dua kali.

**`class Availability` → `rooms_availability`** — satu baris = "user X bisa hadir pada tanggal D di room R"
- tiga kolom: `room_id`, `user_id`, `date (DATE)`.
- `UniqueConstraint(room, user, date)` — satu pilihan tidak bisa tercatat dobel.
- `Index(fields=["room","date"])` — mempercepat "hitung orang per tanggal di room R" (query utama kalender).

**`class Meeting` → `rooms_meeting`** — keputusan admin
- `class Status(TextChoices)`: `APPROVED = "approved", "Disetujui"` dan `CANCELLED = "cancelled", "Dibatalkan"` — nilai yang disimpan di database adalah teks kiri; teks kanan label tampilan.
- `status = CharField(max_length=10, choices=Status.choices)`, `decided_at = DateTimeField(auto_now=True)` (diperbarui otomatis tiap disimpan).
- `UniqueConstraint(room, date)` — satu tanggal hanya boleh punya satu keputusan. **Tidak ada baris = tanggal belum diputuskan.**

**`class Notification` → `rooms_notification`**
- `user`, `room` (FK CASCADE), `message = CharField(255)`, `created_at`, `is_read = BooleanField(default=False)`.
- `ordering = ["-created_at"]` — urutan bawaan terbaru dulu. `Index(user, is_read)` — mempercepat "notifikasi belum dibaca milik user".

### 4.2 `rooms/services.py` — logika di luar view
- `WEEKDAYS` — judul kolom kalender, dimulai Senin. `STATUS_LABEL` — teks status (juga untuk pembaca layar); warna saja tidak cukup untuk aksesibilitas.
- `parse_month(data, today)` — membaca `?y=&m=`. `int(data.get("y"))` bisa melempar `TypeError` (kosong) atau `ValueError` (bukan angka) → ditangkap dan jatuh ke bulan ini.
  Rentang 2000–2100 mencegah tahun aneh yang membuat `date(...)` error.
- `shift_month(year, month, delta)` — mengubah (tahun, bulan) jadi indeks bulan tunggal `year*12 + (month-1)`, menambah `delta`, lalu mengurai balik dengan `//` dan `%`.
  Hasilnya benar melewati pergantian tahun tanpa `if` khusus Januari/Desember.
- `month_bounds(year, month)` — tanggal 1 dan hari terakhir (`calendar.monthrange` mengembalikan jumlah hari).
- `editable_dates(room, year, month, today)` — himpunan tanggal yang **boleh diubah**: belum lewat (`d >= today`) dan belum diputuskan admin (tidak ada di `locked`).
  `locked` diambil dengan satu query `values_list("date", flat=True)`. Dipakai server sebagai "daftar putih" saat menyimpan.
- `build_calendar(room, user, year, month, today, total_members)` — membentuk grid. **Tepat 3 query:**
  1. `Availability...filter(room, date__range).values_list("date").annotate(n=Count("id"))` → `SELECT date, COUNT(id) ... GROUP BY date` → dibungkus `dict` {tanggal: jumlah}.
  2. tanggal yang dipilih user ini (`set`).
  3. keputusan admin {tanggal: status}.
  - `calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)` — daftar minggu; hari di luar bulan bernilai `0` → sel kosong (`None`).
  - Penentuan status (urutan prioritas): keputusan admin → `empty` (0 orang) → `ready` (`room.is_quorum`) → `insufficient`.
  - Tiap sel berisi: `date`, `day`, `count`, `status`, `label`, `mine`, `past`, `today`, `editable`.
  Semua perhitungan dilakukan di memori dari tiga query, tidak ada query per tanggal (kalau per tanggal: sekitar 90 query per halaman).
- `build_candidates(room, today, total_members)` — daftar tanggal mendatang yang sudah dipilih ≥ 1 orang, beserta status; maksimal 60 baris; 2 query (jumlah per tanggal + keputusan).
- `notify_members(room, day, approved)`:
  - `date_format(day, "l, j F Y")` → "Sabtu, 12 Desember 2026" (bahasa mengikuti `LANGUAGE_CODE`).
  - `get_user_model().objects.filter(memberships__room=room).select_related("profile")` — semua anggota + profilnya dalam satu query (JOIN).
  - `Notification.objects.bulk_create([...])` — **satu** `INSERT` banyak baris untuk pop-up.
  - `send_mass_mail([...], fail_silently=True)` — satu koneksi SMTP untuk semua email; hanya untuk user yang punya email **dan** saklar email menyala
    (`getattr(getattr(u, "profile", None), "email_notifications", True)` aman walau profil belum ada). `fail_silently=True` = gagal kirim tidak membatalkan approval.

### 4.3 `rooms/forms.py`
- `RoomForm(ModelForm)` — `fields = ("name", "description", "quorum_percent")`; validasi (1–100, panjang) mengikuti definisi model.
- `JoinForm(Form)` — form biasa (bukan model) berisi `token` 6 karakter; `clean_token` memastikan semuanya angka.

### 4.4 `rooms/views.py`

**Impor (baris 9–35)** — `date` (tanggal Python), `messages` (pesan flash), `login_required` (wajib login), `PermissionDenied` (→ HTTP 403),
`transaction` (transaksi database), `Count/Min/Q` (agregasi SQL), `Http404`, `get_object_or_404`/`redirect`/`render` (jalan pintas view),
`reverse` (nama URL → alamat), `timezone` (tanggal "hari ini" sesuai zona), `url_has_allowed_host_and_scheme` (cek redirect aman), `require_POST` (tolak selain POST), lalu model, form, dan fungsi `services`.

**`get_member_room(user, pk)`** — `Room.objects.filter(memberships__user=user)` = JOIN ke `rooms_membership`, hanya room tempat `user` menjadi anggota;
`select_related("admin")` ikut mengambil admin; `get_object_or_404(..., pk=pk)` → bila bukan anggota hasilnya **404**, bukan 403 — keberadaan room tidak bocor.
Seluruh view room memakai helper ini sehingga pemeriksaan akses tidak mungkin terlupa.

**`detail_url(room, year, month)`** — membangun `/rooms/3/?y=2026&m=12` untuk redirect kembali ke bulan yang sedang dilihat.

**`home`** — hanya merender template dengan form kosong (`RoomForm`, `JoinForm`). Tanpa `@login_required`: Home boleh dilihat tamu.

**`room_list`** (`@login_required`)
- `my_room_ids = Membership.objects.filter(user=...).values("room")` — subquery: id room milik user.
- `Room.objects.filter(pk__in=my_room_ids)` → `WHERE id IN (SELECT room_id ...)`. *Alasan tidak memakai `filter(memberships__user=...)` lalu `Count("memberships")`:* JOIN yang sama akan membuat hitungan selalu 1 (hanya baris milik user).
- `annotate(member_count=Count("memberships", distinct=True), next_meeting=Min("meetings__date", filter=Q(...)))` — jumlah anggota dan tanggal fix terdekat dalam **satu** query.
  `distinct=True` penting: dua JOIN (anggota × meeting) melipatgandakan baris sehingga hitungan tanpa `distinct` salah.
- `.order_by("-created_at")` — room terbaru di atas.

**`room_create`** (`@login_required`, `@require_POST`)
- `form = RoomForm(request.POST)`; jika tidak valid → pesan error + redirect ke Home.
- `with transaction.atomic():` — dua penulisan ini **harus berhasil bersama atau batal bersama**. Jika `Membership` gagal, room juga dibatalkan (tidak ada room tanpa anggota).
- `form.save(commit=False)` — buat objek tanpa menyimpan, supaya `room.admin = request.user` bisa diisi lebih dulu; `room.save()` → `INSERT INTO rooms_room` (token dibuat di `Room.save`).
- `Membership.objects.create(room=room, user=request.user)` → `INSERT INTO rooms_membership`: admin otomatis anggota.
- Redirect ke kalender room baru.

**`room_join`** (POST) — `Room.objects.filter(token=...).first()` (`SELECT ... LIMIT 1`; `None` bila tak ada). `get_or_create` = "ambil jika ada, buat jika belum" — aman dari klik ganda
(constraint `uniq_membership` jadi pengaman terakhir). Pesan sukses hanya bila benar-benar baru (`created`).

**`room_join_link`** — mengurus `/rooms/join/<token>/`. Hanya **GET** untuk menampilkan konfirmasi; bergabung tetap lewat POST. *Alasan:* aturan HTTP — GET tidak boleh mengubah data
(pratinjau tautan di aplikasi chat bisa membuka link otomatis dan tanpa aturan ini mengikutsertakan orang tanpa sadar).

**`room_detail`** (GET)
- `parse_month(request.GET, today)` → bulan yang ditampilkan.
- `memberships = list(room.memberships.select_related("user__profile").order_by("joined_at"))` — anggota + user + profil dalam **satu** query (JOIN bertingkat); `list()` agar hasil dipakai ulang tanpa query lagi.
- `total = len(...)` memakai daftar yang sudah ada (bukan `COUNT` baru). `is_admin = room.admin_id == request.user.id` — membandingkan id tanpa memuat objek.
- `context` — kamus yang dikirim ke template: data room, grid kalender, `prev/next` (bulan sebelum/sesudah), `candidates`, `ready_dates` (hanya yang status `ready` untuk dropdown admin),
  `invite_url` (`request.build_absolute_uri(...)` membangun alamat lengkap `https://domain/rooms/join/<token>/`), dan `fixed_meetings` (maks 10 kegiatan fix mendatang).
- Total query halaman ini sekitar 12 (termasuk sesi, user, dan notifikasi) dan **tidak bertambah** meski anggota/tanggal bertambah.

**`save_availability`** (POST) — "simpan selisih"
- `allowed = editable_dates(...)` — daftar putih tanggal yang boleh diubah.
- Loop `request.POST.getlist("dates")`: `date.fromisoformat(raw)` mengubah teks `2026-12-12` menjadi tanggal; `ValueError` (teks sampah) di-`continue`.
- `submitted &= allowed` — **irisan himpunan**: buang tanggal lampau/terkunci walau dikirim paksa dari luar.
- `current` — pilihan lama user di bulan itu (juga dibatasi `allowed`).
- `submitted - current` = tanggal baru → `bulk_create(..., ignore_conflicts=True)` (satu `INSERT ... ON CONFLICT DO NOTHING`); `current - submitted` = tanggal yang dicabut → satu `DELETE ... WHERE date IN (...)`.
  Semua dalam `transaction.atomic()`; hanya selisih yang ditulis sehingga efisien.

**`meeting_action(request, pk, day=None)`** (POST, khusus admin)
- `room.admin_id != request.user.id` → `raise PermissionDenied` (403).
- `date.fromisoformat(day or request.POST.get("day", ""))` — tanggal dari URL (tombol per baris) **atau** dari form (dropdown Adakan Kegiatan); salah format → 404.
- `action == "approve"`: tolak tanggal lampau; hitung hadir (`COUNT`) & anggota (`COUNT`), **periksa ulang kuorum di server** (tombol mati di browser tidak bisa dipercaya);
  `Meeting.objects.update_or_create(room, date, defaults={"status": APPROVED})` = `UPDATE` bila baris sudah ada, `INSERT` bila belum;
  `transaction.on_commit(lambda: notify_members(...))` — email/pop-up dikirim **hanya setelah** data benar-benar tersimpan.
- `action == "cancel"`: `previous` = status lama; menjadi `cancelled` (upsert); member diberi tahu **hanya jika sebelumnya approved**.
- `action == "reset"`: `Meeting.objects.filter(...).delete()` — satu-satunya penghapusan data lewat tombol di website; tanggal kembali bisa dipilih.
- aksi lain → 404. Terakhir `redirect(back)` ke bulan tanggal tersebut.

**`read_notifications`** (POST) — `unread = Notification.objects.filter(user=..., is_read=False)`; bila `all=1` → `unread.update(is_read=True)` (satu `UPDATE` massal);
jika tidak, hanya id yang dikirim pop-up (`i.isdigit()` memastikan hanya angka masuk query). Redirect ke `next` **hanya bila** `url_has_allowed_host_and_scheme` menyatakan alamatnya di situs ini (anti *open redirect*).

**`notification_list`** — 50 notifikasi terbaru milik user (`select_related("room")`).

### 4.5 `rooms/urls.py`
`app_name = "rooms"` (namespace). Urutan penting: `join/` (POST) didaftar sebelum `join/<str:token>/`; `<int:pk>/` hanya cocok untuk angka (`pk` dikirim ke view sebagai `int`);
`<int:pk>/meeting/` dan `<int:pk>/meeting/<str:day>/` menuju view yang sama (parameter `day=None` di view untuk versi tanpa tanggal). Setiap `name=` dipakai template lewat `{% url 'rooms:...' %}`.

### 4.6 `rooms/context_processors.py` — `site(request)`
Dipanggil untuk **setiap** render template. `context = {"HOME_BANNER": ...}`; bila user login: `unread = Notification.objects.filter(user=user, is_read=False)`;
`unread.count()` → lencana sidebar; `list(unread[:5])` → pop-up (`LIMIT 5`). Dua query ringan (didukung index `(user, is_read)`). Tamu tidak menjalankan query apa pun.

### 4.7 `rooms/admin.py` — `admin.site.register([...])` memunculkan kelima tabel di `/admin/` (antarmuka CRUD siap pakai; dibahas di Bagian 8).

### 4.8 `rooms/tests.py`
`TestCase` membuat **database sementara** `test_tepatin` (karena itu user database perlu hak `CREATEDB`), menjalankan tiap tes dalam transaksi yang di-rollback, lalu menghapusnya — data aslimu tidak tersentuh.
`RoomTestBase.setUp` membuat 5 user, 1 room (kuorum 50%), 4 anggota. Tes mencakup: token 6 digit unik; rumus kuorum; tambah/cabut tanggal; tanggal lampau & terkunci ditolak; non-anggota 404; non-admin 403;
approve ditolak tanpa kuorum; approve → 4 notifikasi + 4 email (`captureOnCommitCallbacks(execute=True)` memaksa `on_commit` berjalan di dalam tes); pembatalan; opt-out email; tautan undangan; halaman notifikasi; saklar Dashboard; buat room; gabung via token; wajib login.

---

## 5. `templates/` — HTML

**Sintaks Django Template (dipakai di semua file):**
`{{ variabel }}` mencetak nilai (otomatis di-*escape* agar aman dari XSS); `{{ nilai|filter }}` mengubah tampilan (mis. `|date:"j F Y"`);
`{% tag %}` logika (`if`, `for`, `url`, `include`, `extends`, `block`); `{# komentar satu baris #}` dan `{% comment %}...{% endcomment %}` untuk komentar beberapa baris
(**`{# #}` tidak boleh lebih dari satu baris** — itu sebabnya komentar panjang memakai `comment`). `{% csrf_token %}` menyisipkan token pelindung CSRF di tiap form POST.

### `base.html` — kerangka semua halaman
- `{% load static %}` — mengaktifkan tag `{% static %}` (alamat file CSS/gambar).
- `<html lang="id">`, `<meta charset="utf-8">`, `<meta name="viewport" ...>` (tampilan mobile benar), `<meta name="color-scheme" content="dark">` (kontrol form bawaan browser ikut gelap).
- `<title>{% block title %}Tepatin{% endblock %}</title>` — "lubang" yang diisi halaman turunan.
- `<link rel="stylesheet" href="{% static 'css/style.css' %}">` — memuat CSS (di production alamatnya berhash).
- `<div class="shell">` — pembungkus 2 kolom (sidebar + isi). `<aside class="sidebar">`:
  - logo `<a class="brand">`; blok `{% if user.is_authenticated %}` menampilkan foto + username (`{% include "includes/avatar.html" with person=user size="sm" %}` menyisipkan potongan template lain dengan variabel).
  - `<nav>` berisi 4 tautan. `{% url 'rooms:list' %}` mengubah nama URL menjadi alamat. `aria-current="page"` menandai menu aktif, ditentukan dari
    `request.resolver_match.url_name` (nama URL yang sedang dibuka) dan `.app_name`. `<svg class="icon">` = ikon sebaris (digambar dengan garis, diwarnai CSS lewat `currentColor`).
  - lencana `{% if unread_count %}<span class="nav__badge">` — dari context processor.
  - `sidebar__foot`: user login → **form POST** Keluar (logout harus POST); tamu → tombol Masuk/Daftar.
- `<div class="content">`: `{% for message in messages %}` menampilkan pesan flash (`message.tags` = `success`/`error` → kelas CSS); `{% block content %}{% endblock %}` = tempat isi tiap halaman.
- Pop-up: `{% if popup_notifications %}` … daftar pesan + form POST "Tutup" berisi `next` (halaman sekarang) dan `ids` tersembunyi (id yang sedang tampil). Tanpa JavaScript.

### `includes/` — potongan yang dipakai ulang
- `avatar.html` — `{% if person.profile.avatar %}` tampil `<img>`; kalau tidak, huruf pertama username (`|slice:":1"|upper`). Jika `profile` tidak ada, Django diam-diam menganggapnya kosong (tidak error).
- `form_fields.html` — mengulang `{% for field in form %}`: label, `{{ field }}` (inputnya), bantuan, error. Jika `field.field.widget.input_type == "checkbox"` tampil sebagai **saklar** (`<label class="toggle">` + `<span class="toggle__track">` yang digambar CSS).
  Satu template untuk semua form → tampilan seragam.
- `join_form.html` — input token `pattern="[0-9]{6}"` `maxlength="6"` `inputmode="numeric"` (keyboard angka di HP) + tombol. Validasi di browser hanya kenyamanan; yang menentukan tetap `JoinForm` di server.
- `create_room.html` — `<details><summary class="btn">…</summary><form>…</form></details>`: elemen HTML bawaan yang membuka/menutup sendiri → "klik Create room, form muncul" tanpa JavaScript.

### `rooms/home.html`
- `{% extends "base.html" %}` — mewarisi kerangka; hanya mengisi `block title` dan `block content`.
- `<section class="hero" style="--hero-image: url('{% static HOME_BANNER %}')">` — nama file wallpaper dari settings dimasukkan sebagai **variabel CSS**; CSS memakainya sebagai gambar latar.
- Blok `{% if user.is_authenticated %}`: login → tombol Create room + form gabung; tamu → tautan Masuk (`?next=` membawa kembali ke Home setelah login) dan Daftar.
- `<ol class="flow__steps">` — daftar **bernomor** karena memang urutan langkah.

### `rooms/list.html` — `{% for room in rooms %}` membuat card; `{% if room.admin_id == user.id %}` menandai "kamu admin"; `room.next_meeting|date:"l, j F Y"` (hasil `annotate` di view).
Seluruh card adalah satu `<a>` → klik di mana saja masuk room. `{% else %}` pada blok `if rooms` menampilkan keadaan kosong.

### `rooms/join_confirm.html` — konfirmasi gabung: form POST ke `rooms:join` dengan `<input type="hidden" name="token">`.
### `rooms/notifications.html` — daftar notifikasi; `date-row--unread` (garis aksen) untuk yang belum dibaca; tombol "Tandai semua dibaca" mengirim `all=1`.

### `rooms/detail.html` — halaman terpenting
- **Kepala:** nama room, tujuan (`{% if room.description %}`), fakta singkat (admin, jumlah anggota, batas hadir `{{ needed }}`).
- **Form kalender** `method="post" action="{% url 'rooms:availability' room.pk %}"`, dengan dua input tersembunyi `y` dan `m` supaya server tahu bulan mana yang disimpan.
- Navigasi bulan: `<a href="?y={{ prev.0 }}&amp;m={{ prev.1 }}">` — `prev` adalah pasangan (tahun, bulan) → `.0` dan `.1`. `&amp;` = tanda `&` yang benar di HTML.
- Grid: `{% for name in weekdays %}` judul hari; `{% for week in weeks %}{% for day in week %}` — dua loop menghasilkan sel; `{% if day %}` untuk tanggal, `{% else %}` untuk sel kosong.
- **Satu tanggal = satu checkbox**: `<input type="checkbox" name="dates" value="{{ day.date.isoformat }}" {% if day.mine %}checked{% endif %} {% if not day.editable %}disabled{% endif %}>`.
  Browser mengirim semua checkbox yang dicentang dengan nama `dates` (daftar tanggal) saat Simpan; checkbox `disabled` tidak ikut terkirim — selaras dengan aturan `editable_dates` di server.
  `<span class="tile tile--{{ day.status }}…">` memberi kelas CSS sesuai status; `tile__count` = `4/8`; `tile__dot` = titik "dipilih"; `<span class="sr-only">` = teks status untuk pembaca layar.
- **Legenda** — `<i class="swatch swatch--…">` kotak warna kecil + penjelasan.
- **Kandidat tanggal** — `<ol class="date-list">` dari `candidates`; `chip chip--{{ c.status }}` (label+warna); untuk admin ada form per baris dengan `action="{% url 'rooms:meeting_action' room.pk c.date.isoformat %}"`
  dan tombol `name="action" value="cancel"` atau `reset`.
- **Kolom kanan** — Admin Actions (hanya `{% if is_admin %}`): `<select name="day">` berisi `ready_dates` (`{% empty %}` bila kosong → `disabled`), `<input type="hidden" name="action" value="approve">`, tombol "Adakan Kegiatan";
  Undang anggota: token + `<input class="copy-field" readonly value="{{ invite_url }}">` (bisa dipilih/disalin tanpa JavaScript); Fixed Meeting (`{% for ... %}{% empty %}`);
  Members; Time: `{% now "H" %}:{% now "i" %}` (jam server saat halaman dimuat).

### `accounts/dashboard.html`, `login.html`, `register.html`
- `login.html`: form POST + `{% include "includes/form_fields.html" %}` + `<input type="hidden" name="next" value="{{ next }}">` (halaman tujuan setelah login). Variabel `form` dan `next` disediakan `LoginView`.
- `register.html`: sama, tanpa `next`.
- `dashboard.html`: kartu profil (foto besar, username, `user.email|default:"..."`, tanggal bergabung `date_joined|date:"j F Y"`);
  form **Account Settings** dengan `enctype="multipart/form-data"` (**wajib** agar file foto ikut terkirim); daftar agenda dari `upcoming`; `<details class="agenda__past">` menyembunyikan agenda lampau.

---

## 6. `static/css/style.css`

Pembagian bagian (nomor di komentar file):
1. **Token** `:root { --bg, --surface, --accent, --yellow, --green, --red, ... }` — warna sebagai variabel CSS; ganti satu tempat, seluruh situs berubah.
2. **Dasar** — `box-sizing: border-box` (lebar termasuk padding agar hitungan tata letak masuk akal), warna/ukuran huruf, `:focus-visible` (cincin fokus keyboard), `.sr-only` (teks hanya untuk pembaca layar).
3. **Shell & sidebar** — `.shell { display: grid; grid-template-columns: 15rem minmax(0, 1fr) }` = dua kolom (sidebar tetap, isi lentur; `minmax(0, 1fr)` mencegah isi melebar keluar).
   `.sidebar { position: sticky; top: 0; height: 100vh }` = menempel saat halaman di-scroll. `.nav__item[aria-current="page"]` memberi latar pada menu aktif.
4. **Komponen** — `.btn` (+ varian), `.card`, form (`input`, `select`), **saklar** (checkbox disembunyikan, `.toggle__track` digambar, `input:checked + .toggle__track` mengubah warna & menggeser bulatan),
   `.chip--*` (warna status), `.popup` + `@keyframes popup-in` (satu animasi masuk), `.date-row` (baris daftar).
5. **Home** — `.hero` memakai tiga lapis latar: gradasi gelap di kiri (agar teks terbaca), `var(--hero-image)` (wallpaper), dan warna cadangan bila gambar hilang. `.popover__panel { position: absolute }` = form Create room melayang di bawah tombol.
6. **Rooms** — `.room-grid { grid-template-columns: repeat(auto-fill, minmax(16rem, 1fr)) }` = jumlah kolom menyesuaikan lebar layar tanpa media query.
7. **Kalender** — inti trik tanpa JavaScript:
   - `.cell input { position: absolute; opacity: 0; inset: 0 }` — checkbox asli tak terlihat tapi menutupi seluruh kotak (klik di mana saja = centang) dan tetap bisa difokus keyboard.
   - `.tile` — kotak yang terlihat; variabel `--fill`, `--ring`, `--ink`, `--count` diatur per status (`.tile--insufficient { --ring: var(--yellow) }`, dst.), sehingga satu aturan dasar melayani semua status.
   - `.cell input:checked:not(:disabled) + .tile { --fill: #2a3277 }` — **selektor saudara `+`**: kotak tepat setelah checkbox yang dicentang berubah warna. Inilah yang membuat tanggal langsung biru tanpa JavaScript.
   - `.cell input:checked + .tile .tile__dot` — titik terang untuk tanggal yang kamu pilih (juga pada tanggal terkunci).
   - `.tile--past { opacity: .4 }`, `.tile--today { box-shadow: ... }` — redup untuk lampau, cincin untuk hari ini.
   - `.calendar { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)) }` — 7 kolom hari; `aspect-ratio: 1 / 1` membuat kotak persegi.
8. **Dashboard & auth** — tata letak dua kolom dan kartu profil.
9. **Responsif** — `@media (max-width: 1100px)` panel kanan turun di bawah kalender; `900px` sidebar menjadi bilah atas; `560px` angka hitungan disembunyikan agar kotak tidak sesak;
   `prefers-reduced-motion` mematikan animasi bagi pengguna yang memintanya.

---

## 7. Koneksi ke database dan pgAdmin 4

### 7.1 Rantai koneksi, dari file `.env` sampai baris di tabel

```
.env  (DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT)
  │ dibaca oleh load_dotenv() di config/settings.py  → os.environ
  ▼
settings.py: postgres_config() menyusun kamus DATABASES["default"]
  ▼
Django (django.db.connections["default"])   ← dibuat lazy: baru membuka koneksi saat query PERTAMA
  ▼
psycopg (driver) membuka koneksi TCP ke  DB_HOST:DB_PORT  (localhost:5432)  dan login sebagai DB_USER
  ▼
Server PostgreSQL → database "tepatin" → tabel accounts_profile, rooms_room, auth_user, ...
  ▲
pgAdmin 4 (aplikasi terpisah) membuka koneksi sendiri ke server & database yang sama
```

**Folder/file mana yang "terhubung" ke database?** Hanya satu tempat yang *menentukan alamat* database: `config/settings.py` (`DATABASES`). Semua file lain
tidak pernah menyebut alamat atau password; mereka cukup memakai **ORM** Django, dan ORM memakai koneksi dari settings:

| File | Cara menyentuh database |
|---|---|
| `config/settings.py` | **menentukan** koneksi (host, port, nama, user, password) |
| `accounts/models.py`, `rooms/models.py` | **mendefinisikan** tabel & kolom |
| `*/migrations/*.py` (dibuat `makemigrations`) | **perintah pembuatan/perubahan tabel** (`CREATE TABLE`, `ALTER TABLE`) |
| `rooms/views.py`, `rooms/services.py`, `accounts/views.py`, `rooms/context_processors.py` | **membaca & menulis** data (SELECT/INSERT/UPDATE/DELETE) lewat ORM |
| `accounts/signals.py` | menulis otomatis (membuat `Profile` saat user baru) |
| `accounts/forms.py`, `rooms/forms.py` (ModelForm) | `form.save()` → INSERT/UPDATE |
| `accounts/admin.py`, `rooms/admin.py` | antarmuka admin → CRUD semua tabel |
| `templates/*.html` | **tidak** menyentuh database langsung, tetapi iterasi `{% for %}` atas queryset memicu query |
| `rooms/tests.py` | membuat & menghapus database sementara `test_tepatin` |

### 7.2 `DATABASES` di `settings.py` — baris per baris
- `def postgres_config()` — membangun kamus koneksi.
- `options = {}` — opsi ekstra untuk driver. `pooled = env("DB_POOLER") == "1"` — penanda koneksi lewat *connection pooler* (PgBouncer).
- `url = env("DATABASE_URL")`; jika ada → `urlparse(url)` memecah `postgresql://USER:PASS@HOST:5432/NAMA?sslmode=require` menjadi bagian-bagian:
  `NAME` = path tanpa `/` pertama, `USER`/`PASSWORD` (`unquote` mengembalikan karakter spesial seperti `%40` → `@`), `HOST`, `PORT`.
- `parse_qs(parsed.query).get("sslmode")` — mengambil `sslmode=require` dari ujung URL (Neon mewajibkan SSL).
- `pooled = pooled or "-pooler" in config["HOST"]` — host Neon yang mengandung `-pooler` otomatis memakai mode pooler.
- `else:` (tidak ada URL) → ambil `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, dengan bawaan `tepatin`/`postgres`/`localhost`/`5432`.
- `if pooled:` → `DISABLE_SERVER_SIDE_CURSORS = True` dan `options["prepare_threshold"] = None`: PgBouncer mode transaksi tidak menjamin satu koneksi dipakai terus,
  sedangkan *server-side cursor* dan *prepared statement* otomatis mengandalkan itu.
- `config["ENGINE"] = "django.db.backends.postgresql"` — memilih backend PostgreSQL (memakai psycopg).
- `config["CONN_MAX_AGE"] = int(env("DB_CONN_MAX_AGE", "60"))` — koneksi dipakai ulang hingga 60 detik (membuka koneksi tiap request lambat). `0` = tutup tiap request.
- Terakhir: `if env("DB_ENGINE") == "sqlite3": ... else: DATABASES = {"default": postgres_config()}` — PostgreSQL kecuali kamu sengaja meminta SQLite.

### 7.3 Dari `models.py` menjadi tabel (migrasi)
1. `python manage.py makemigrations accounts rooms` — Django **membandingkan** `models.py` dengan riwayat migrasi dan menulis file `accounts/migrations/0001_initial.py`, `rooms/migrations/0001_initial.py`
   (instruksi "buat tabel X dengan kolom Y"). Belum menyentuh database. **File ini harus ikut di-commit ke Git** (dibutuhkan saat deployment).
2. `python manage.py migrate` — menjalankan migrasi yang belum tercatat: membuat tabel + constraint + index, lalu mencatatnya di tabel `django_migrations`.
   Tabel Django sendiri ikut dibuat (`auth_user`, `django_session`, `django_admin_log`, `auth_permission`, ...).
3. Ingin melihat SQL-nya? `python manage.py sqlmigrate rooms 0001`.
4. Setiap kali `models.py` berubah (kolom baru dsb.), ulangi langkah 1–2; migrasi baru (`0002_...`) hanya berisi perubahannya.

**Tabel yang terbentuk (kolom penting; `id` selalu ada):**

| Tabel | Kolom | Kunci/relasi |
|---|---|---|
| `auth_user` | username, email, password (hash), date_joined, is_staff, ... | tabel bawaan Django |
| `accounts_profile` | user_id, avatar, email_notifications | `user_id` → `auth_user.id` (UNIQUE) |
| `rooms_room` | name, description, token, admin_id, quorum_percent, created_at | `admin_id` → `auth_user.id`; `token` UNIQUE |
| `rooms_membership` | room_id, user_id, joined_at | FK ke room & user; UNIQUE (room_id, user_id) |
| `rooms_availability` | room_id, user_id, date | FK ke room & user; UNIQUE (room, user, date); index (room_id, date) |
| `rooms_meeting` | room_id, date, status, decided_at | FK ke room; UNIQUE (room_id, date) |
| `rooms_notification` | user_id, room_id, message, created_at, is_read | FK ke user & room; index (user_id, is_read) |

```
auth_user 1──1 accounts_profile
auth_user 1──* rooms_room (sebagai admin)
auth_user 1──* rooms_membership *──1 rooms_room      ← penghubung many-to-many
auth_user 1──* rooms_availability *──1 rooms_room
auth_user 1──* rooms_notification *──1 rooms_room
rooms_room 1──* rooms_meeting
```

### 7.4 Apa yang dikirim ORM ke PostgreSQL (contoh)
| Kode Python | SQL |
|---|---|
| `Room.objects.filter(token="237187").first()` | `SELECT ... FROM rooms_room WHERE token = '237187' ORDER BY id LIMIT 1` |
| `Availability.objects.filter(room=r).values_list("date").annotate(n=Count("id"))` | `SELECT date, COUNT(id) FROM rooms_availability WHERE room_id = 3 GROUP BY date` |
| `Membership.objects.get_or_create(room=r, user=u)` | `SELECT ...` lalu bila tak ada `INSERT INTO rooms_membership ...` |
| `Availability.objects.bulk_create([...], ignore_conflicts=True)` | `INSERT INTO rooms_availability ... ON CONFLICT DO NOTHING` |
| `Notification.objects.filter(user=u, is_read=False).update(is_read=True)` | `UPDATE rooms_notification SET is_read = true WHERE user_id = 5 AND is_read = false` |
| `Meeting.objects.filter(room=r, date=d).delete()` | `DELETE FROM rooms_meeting WHERE room_id = 3 AND date = '2026-12-12'` |

Ingin melihat query sungguhan? Di terminal Django shell: `print(queryset.query)`, atau pasang `django-debug-toolbar` saat belajar.

### 7.5 Menghubungkan pgAdmin 4 dan melihat semua data

**Database lokal:** pgAdmin otomatis mendaftarkan server lokal saat instalasi.
1. Buka pgAdmin 4 → panel kiri **Servers → PostgreSQL <versi>** → masukkan password `postgres` (atau pilih terhubung dengan `tepatin_user`).
2. **Databases → tepatin → Schemas → public → Tables** — di sini semua tabel muncul setelah `migrate`.
3. Klik kanan tabel (mis. `rooms_availability`) → **View/Edit Data → All Rows** — data yang dimasukkan lewat website muncul di sini (tekan tombol refresh/`F5` untuk memuat ulang).

**Jika server belum terdaftar (atau database di cloud seperti Neon):** klik kanan **Servers → Register → Server…**
- tab *General* → Name: bebas (mis. `Tepatin Lokal` / `Tepatin Neon`).
- tab *Connection* → Host name/address: `localhost` (Neon: host dari connection string, mis. `ep-xxxx.ap-southeast-1.aws.neon.tech`, **tanpa** `-pooler` untuk pekerjaan admin);
  Port: `5432`; Maintenance database: `tepatin` (Neon: `neondb`); Username & Password sesuai.
- tab *SSL* (khusus cloud) → SSL mode: `require`. **Save**.

**Query Tool (SQL bebas):** klik kanan database → **Query Tool** → tulis SQL → `F5` untuk menjalankan.
```sql
-- Semua pilihan tanggal beserta nama room dan username (menggabungkan 3 tabel)
SELECT r.name AS room, u.username, a.date
FROM rooms_availability a
JOIN rooms_room r ON r.id = a.room_id
JOIN auth_user u ON u.id = a.user_id
ORDER BY r.name, a.date, u.username;

-- Jumlah anggota yang hadir per tanggal di room 1 (persis perhitungan kalender)
SELECT date, COUNT(*) AS hadir
FROM rooms_availability WHERE room_id = 1
GROUP BY date ORDER BY date;
```

**Mengambil data keluar:**
- Hasil query → ikon unduh (**Download as CSV**) di panel hasil.
- Per tabel: klik kanan tabel → **Import/Export Data…** (Export → format CSV).
- Seluruh database (cadangan): klik kanan database **tepatin → Backup…** (format *Custom*), atau terminal: `pg_dump -U tepatin_user -h localhost -Fc -f tepatin.dump tepatin`. Pulihkan dengan **Restore…** / `pg_restore`.
- Lewat Django: `python manage.py dumpdata rooms --indent 2 > rooms.json` (JSON), atau `/admin/`.

> **Penting:** pgAdmin dan Django menulis ke database yang sama, tetapi pgAdmin **tidak** menjalankan kode Django: tidak ada validasi model, tidak ada signal (profil tidak otomatis dibuat),
> tidak ada hash password, dan **tidak ada penghapusan berantai** (lihat Bagian 8.4). Gunakan pgAdmin terutama untuk *melihat* dan *mengambil* data.

---

## 8. Create, Update, Delete — dan relasi antar tabel

### 8.1 Empat cara, dari yang paling aman

| Cara | Cocok untuk | Validasi & signal Django | Hapus berantai |
|---|---|---|---|
| **Website** (tombol & form) | pemakaian normal | ya | ya |
| **Django admin** `/admin/` | pengelola: lihat/ubah/hapus baris tabel mana pun | ya | **ya** (dan menampilkan daftar yang akan ikut terhapus) |
| **Django shell** `python manage.py shell` | operasi massal / perbaikan data | ya | ya |
| **pgAdmin / SQL** | melihat, mengekspor, perbaikan darurat | **tidak** | **tidak** |

**Yang sudah bisa dilakukan lewat website (CRUD per tabel):**
- `rooms_room`: *Create* (Create room). Update/Delete room belum ada tombolnya → lewat admin.
- `rooms_membership`: *Create* (gabung via token/tautan). Keluar/ganti anggota belum ada tombolnya → admin.
- `rooms_availability`: *Create* (centang + Simpan), *Delete* (hilangkan centang + Simpan) — tidak ada Update karena baris hanya "ada atau tidak ada".
- `rooms_meeting`: *Create/Update* (Adakan Kegiatan / Batalkan), *Delete* (Buka kembali).
- `rooms_notification`: *Create* otomatis saat approve/cancel, *Update* `is_read` (Tutup / Tandai dibaca).
- `accounts_profile`: *Update* (foto, saklar email). `auth_user`: *Create* (Daftar).

### 8.2 Lewat Django admin (disarankan untuk mengelola data)
1. `python manage.py createsuperuser` (sekali), jalankan server, buka <http://127.0.0.1:8000/admin/> dan login.
2. Daftar tabel ada di halaman utama (**Rooms**, **Memberships**, **Availabilitys**, **Meetings**, **Notifications**, **Profiles**, **Users**).
3. **Create:** tombol **Add** di sisi kanan tabel → isi form → **Save**. **Update:** klik baris → ubah → **Save**. **Delete:** klik baris → **Delete** di bawah, atau centang beberapa baris di daftar → menu *Action* → *Delete selected*.
4. Sebelum menghapus, admin menampilkan halaman **"Are you sure?"** berisi **seluruh baris terkait yang akan ikut terhapus** (mis. hapus satu Room → tertulis berapa Membership, Availability, Meeting, Notification ikut hilang). Baca sebelum menekan *Yes, I'm sure*.

### 8.3 Lewat Django shell
```python
python manage.py shell
>>> from django.contrib.auth.models import User
>>> from rooms.models import Room, Membership, Availability
>>> admin = User.objects.get(username="hana")

# CREATE
>>> r = Room.objects.create(name="Trip Bromo", admin=admin, quorum_percent=50)   # token dibuat otomatis
>>> Membership.objects.create(room=r, user=admin)

# READ
>>> Room.objects.filter(admin=admin)
>>> r.memberships.count()

# UPDATE (satu baris)
>>> r.name = "Trip Bromo 2027"; r.save()
# UPDATE (banyak baris, satu query)
>>> Availability.objects.filter(room=r).update(date="2027-01-10")

# DELETE
>>> Availability.objects.filter(room=r, user=admin).delete()   # hanya baris itu
>>> r.delete()      # hapus room + SEMUA baris yang terhubung (lihat 8.4); mengembalikan jumlah baris per tabel
```

### 8.4 Apakah harus menghapus tiap baris yang terhubung? Bergantung pada *cara* menghapus

**Jawaban singkat:** lewat **website/admin/shell (Django) tidak perlu** — Django menghapus baris terkait otomatis. Lewat **pgAdmin/SQL langsung wajib**: baris turunan harus dihapus dulu, kalau tidak PostgreSQL menolak.

**Mengapa berbeda?** Di model kita setiap relasi ditulis `on_delete=models.CASCADE`. Itu **perintah untuk Django (Python)**, bukan aturan di database:
saat memanggil `.delete()`, Django sendiri mencari baris yang menunjuk ke baris tersebut dan menghapusnya lebih dulu. Foreign key di PostgreSQL dibuat **tanpa** `ON DELETE CASCADE`,
sehingga `DELETE FROM rooms_room WHERE id = 3;` di pgAdmin gagal dengan galat seperti
`update or delete on table "rooms_room" violates foreign key constraint ... on table "rooms_membership"`.

**Apa yang ikut terhapus bila kamu menghapus (lewat Django):**

| Yang dihapus | Ikut terhapus otomatis |
|---|---|
| satu **Room** | semua `Membership`, `Availability`, `Meeting`, `Notification` milik room itu |
| satu **User** | `Profile`-nya, semua `Membership`/`Availability`/`Notification`-nya, riwayat admin, **dan semua Room yang ia buat sebagai admin** (berikut isinya — anggota lain kehilangan room itu) |
| satu **Membership** | hanya baris itu (pilihan tanggal user di room itu tetap ada kecuali dihapus terpisah) |
| satu **Availability** / **Meeting** / **Notification** | hanya baris itu (tidak ada tabel yang bergantung padanya) |

> **Hati-hati:** menghapus akun user yang menjadi admin menghapus rooms-nya. Itu akibat `admin = ForeignKey(..., on_delete=CASCADE)`.
> Bila ingin sebaliknya, ganti ke `PROTECT` (menghapus user ditolak selama ia masih admin room) atau pindahkan admin dulu. Mengubah ini = mengubah `models.py` + `makemigrations` + `migrate`.

**Menghapus lewat SQL (pgAdmin) dengan benar** — hapus dari tabel **anak** ke **induk**. Constraint Django bersifat *deferred* (diperiksa saat transaksi selesai), sehingga satu transaksi berikut aman:
```sql
BEGIN;
DELETE FROM rooms_notification  WHERE room_id = 3;
DELETE FROM rooms_availability  WHERE room_id = 3;
DELETE FROM rooms_meeting       WHERE room_id = 3;
DELETE FROM rooms_membership    WHERE room_id = 3;
DELETE FROM rooms_room          WHERE id      = 3;
COMMIT;      -- ketik ROLLBACK; sebagai gantinya bila ada yang salah
```
Untuk menghapus **user** lewat SQL, hapus dulu semua rujukannya: `accounts_profile`, `rooms_membership`, `rooms_availability`, `rooms_notification`, room miliknya (beserta isinya seperti di atas),
`django_admin_log`, `auth_user_groups`, `auth_user_user_permissions`, baru `auth_user` — itu sebabnya untuk user **sangat disarankan lewat admin/shell**.

**Create/Update lewat SQL (jika terpaksa):**
```sql
UPDATE rooms_room SET name = 'Trip Bromo 2027', quorum_percent = 60 WHERE id = 3;           -- update aman
INSERT INTO rooms_room (name, description, token, admin_id, quorum_percent, created_at)       -- jangan isi kolom id
VALUES ('Tes', '', '123456', 1, 50, NOW());                                                  -- (id dibuat otomatis oleh sequence)
```
Jebakan: `INSERT` manual **tidak** membuat `Membership` admin atau `Profile` (itu dilakukan kode Python), kolom `password` berisi hash (jangan diubah manual — gunakan admin / `changepassword`),
dan token harus unik 6 digit.

**Praktik baik sebelum menghapus:** buat cadangan (Bagian 7.5), baca halaman konfirmasi admin, dan untuk data yang mungkin ingin dipulihkan pertimbangkan "soft delete" (kolom `is_active`/`deleted_at` alih-alih menghapus).

---

## 9. Deployment di Vercel + Neon (PostgreSQL)

### 9.1 Kenapa database lokal tidak ikut ke Vercel

`DB_HOST=localhost` berarti "komputer yang menjalankan program" — saat di Vercel, itu server Vercel sendiri, bukan laptopmu, dan di sana tidak ada PostgreSQL.
Laptopmu juga tidak bisa dijangkau dari internet. Jadi website yang di-deploy butuh **database yang hidup di internet**. Di panduan ini: **Neon** (PostgreSQL terkelola yang bisa dipasang langsung dari Vercel).
Database lokal tetap dipakai untuk belajar/pengembangan; Neon dipakai oleh website online. Keduanya berstruktur sama karena dibangun dari migrasi yang sama; **isi** datanya terpisah.

Dua hal lain yang perlu dipahami tentang Vercel:
- **Serverless:** kode berjalan sebagai fungsi yang dinyalakan saat ada request (tidak ada server yang menyala terus dan tidak ada terminal untuk `migrate`).
  Maka perintah database seperti `migrate` dijalankan **dari komputermu** ke database Neon (langkah 9.4).
- **Disk sementara/hanya-baca:** file yang ditulis saat berjalan (mis. foto unggahan) tidak permanen. Karena itu `AVATAR_UPLOAD_ENABLED` otomatis `0` di Vercel (tampil inisial).
  Untuk foto permanen dibutuhkan penyimpanan luar (S3/Cloudinary dll. lewat `django-storages`) — di luar cakupan versi ini.

### 9.2 Yang sudah disiapkan di kode (dan alasannya)
Menurut dokumentasi Vercel untuk Django (diakses Desember 2026): Vercel mendeteksi proyek lewat `manage.py`, membaca `DJANGO_SETTINGS_MODULE` dari situ, dan mencari objek aplikasi dari `WSGI_APPLICATION`;
selama `STATIC_ROOT` ada, `collectstatic` dijalankan **otomatis** saat build dan file static dilayani dari CDN Vercel. Karena itu proyek ini **tidak memerlukan `vercel.json`**.

| Perubahan | Alasan |
|---|---|
| `WSGI_APPLICATION = "config.wsgi.application"` & `manage.py` di akar | agar Vercel menemukan aplikasi |
| `STATIC_ROOT` + WhiteNoise `CompressedManifestStaticFilesStorage` (aktif saat `DEBUG=0`) | CSS dikumpulkan saat build dan dilayani CDN |
| `ON_VERCEL`: tambah `.vercel.app` ke `ALLOWED_HOSTS` & `https://*.vercel.app` ke `CSRF_TRUSTED_ORIGINS` | domain bawaan Vercel diizinkan tanpa konfigurasi manual |
| `SECURE_PROXY_SSL_HEADER` | Django tahu request aslinya HTTPS (CSRF, tautan undangan `https://`) |
| `DATABASE_URL` dibaca & dipecah (termasuk `?sslmode=require`) | Neon/Vercel memberi satu string koneksi |
| Deteksi `-pooler` → `DISABLE_SERVER_SIDE_CURSORS` + `prepare_threshold=None` | kompatibel dengan PgBouncer milik Neon |
| `AVATAR_UPLOAD_ENABLED` mati di Vercel | disk tidak permanen |
| `psycopg[binary]` di `requirements.txt` | driver PostgreSQL tanpa kompilasi |

### 9.3 Langkah demi langkah

**A. Simpan kode ke GitHub** (Vercel mengambil kode dari sana)
1. `python manage.py makemigrations accounts rooms` bila belum, pastikan folder `accounts/migrations/` dan `rooms/migrations/` berisi `0001_initial.py`. **File migrasi wajib di-commit.**
2. Di terminal proyek: `git init` → `git add .` → `git commit -m "Tepatin"`. Buat repository kosong di github.com (**New repository**, tanpa README), lalu jalankan dua perintah yang GitHub tampilkan (`git remote add origin ...` dan `git push -u origin main`).
3. Periksa di GitHub bahwa `.env`, `env/`, `db.sqlite3` **tidak** ada (sudah dicegah `.gitignore`).

**B. Impor proyek ke Vercel**
1. Buka vercel.com → **Sign Up / Log In** (paling mudah dengan **Continue with GitHub**).
2. Dashboard → **Add New… → Project** → di daftar *Import Git Repository* klik **Import** pada repo `tepatin` (jika tidak tampil: **Adjust GitHub App Permissions** untuk mengizinkan repo itu).
3. Layar konfigurasi: *Framework Preset* sebaiknya terdeteksi Django/Python (biarkan). *Root Directory*: biarkan `./` (karena `manage.py` ada di akar repo).
4. Buka bagian **Environment Variables** dan tambahkan (Name → Value, klik **Add** tiap baris):
   - `DJANGO_SECRET_KEY` → string acak panjang baru (buat dengan `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`). *Alasan:* kunci production tidak boleh sama dengan kunci lokal.
   - `DJANGO_DEBUG` → `0`. *Alasan:* `1` membocorkan detail internal ke pengunjung dan mematikan pengaturan aman.
   - (opsional, email) `EMAIL_BACKEND` → `django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (App Password Gmail), `DEFAULT_FROM_EMAIL`.
   - **Jangan** isi `DATABASE_URL` sekarang; ia akan diisi otomatis oleh integrasi Neon.
5. Klik **Deploy**. Build berhasil walau database belum ada (halaman yang butuh database baru akan error sampai langkah D–E selesai).

**C. Buat database Neon dari Vercel**
1. Di proyek Vercel: tab **Storage** → **Create Database** (atau buka **vercel.com/marketplace/neon** → **Install**).
2. Pilih **Neon** (Postgres) → ikuti dialog: pilih paket (ada paket gratis; cek batas dan harga terbaru), isi **nama database**, dan pilih **region**
   (pilih yang terdekat dengan pengguna, mis. **Singapore**; fungsi Vercel sebaiknya satu kawasan dengan database agar cepat — atur di *Project Settings → Functions → Function Region*, nama menu bisa sedikit berbeda).
3. Pada langkah **Connect Project**, pilih proyek `tepatin` dan lingkungan **Production** (dan **Preview** bila ingin) → konfirmasi. Vercel otomatis menambahkan environment variable koneksi
   (umumnya `DATABASE_URL` untuk koneksi *pooled*, serta variabel lain seperti versi *unpooled*). Lihat nama persisnya di **Project Settings → Environment Variables**.
   Catatan dokumentasi Vercel: *deployment yang sudah ada tidak menerima variabel baru* — karena itu perlu **Redeploy** (langkah E).

**D. Buat tabel di Neon dari komputermu (`migrate`)**
1. Ambil string koneksi **direct (unpooled)**: tab **Storage** → klik database → **Open in Neon** → di Neon Console buka proyeknya → tombol **Connect** → matikan opsi *Connection pooling* → salin string `postgresql://USER:PASSWORD@ep-....neon.tech/neondb?sslmode=require`.
   *Alasan memilih direct:* `migrate` adalah pekerjaan administrasi sekali jalan; direct lebih aman untuk perintah skema.
2. Di terminal proyek (dengan `(env)` aktif), **PowerShell**:
   ```powershell
   $env:DATABASE_URL = "postgresql://USER:PASSWORD@ep-xxxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require"
   python manage.py migrate
   python manage.py createsuperuser
   Remove-Item Env:DATABASE_URL
   ```
   (CMD: `set DATABASE_URL=...` lalu `set DATABASE_URL=` untuk menghapus.) Variabel ini hanya hidup di jendela terminal itu; `config/settings.py` memprioritaskan `DATABASE_URL` di atas `DB_*` di `.env`,
   jadi perintah di atas menyasar Neon, bukan database lokal. Selesai `Remove-Item`, perintah berikutnya kembali ke database lokal.
3. Periksa di Neon Console → **Tables** (atau pgAdmin, lihat 9.5) bahwa tabel `rooms_room`, `auth_user`, dll. sudah ada.

**E. Deploy ulang agar membaca variabel database**
Vercel → tab **Deployments** → deployment terbaru → menu **⋯** → **Redeploy**. Setelah selesai, klik **Visit** (alamat `https://nama-proyek.vercel.app`). Coba daftar akun, buat room, centang tanggal.
Mulai sekarang setiap `git push` ke GitHub memicu deployment baru otomatis. Jika kamu menambah kolom di `models.py`: `makemigrations` → commit → `push` → jalankan lagi `migrate` ke Neon (langkah D) → website baru memakai skema baru.

**F. (Opsional) Memindahkan data lokal ke Neon** — biasanya tidak perlu untuk data uji. Jika perlu: `pg_dump -U tepatin_user -h localhost -Fc -f tepatin.dump tepatin`, lalu
`pg_restore --no-owner --clean --if-exists -d "<string koneksi direct Neon>" tepatin.dump`. (Lewati langkah `migrate` bila memakai cara ini.)

### 9.4 Alur request di Vercel
```
Browser ─HTTPS─► CDN Vercel ──/static/*──► CSS (hasil collectstatic)
                     │
                     └─ selain itu ─► Vercel Function (Django, config.wsgi.application)
                                          │  psycopg + DATABASE_URL (SSL)
                                          ▼
                                    Neon PostgreSQL (internet)  ◄── pgAdmin 4 (laptopmu)
```

### 9.5 pgAdmin 4 ke database Neon
Register Server seperti Bagian 7.5: Host = host dari string koneksi (versi direct), Port `5432`, Maintenance database `neondb` (atau nama dari string koneksi), User/Password dari string, tab **SSL → SSL mode: require**.
Hati-hati: data di sini adalah data **production** — pakai untuk melihat/mengekspor; perubahan manual melewati validasi Django (Bagian 8).

### 9.6 Hal yang perlu diketahui
- Neon (paket gratis) biasanya menidurkan komputasi database saat sepi; request pertama setelah lama diam bisa lebih lambat beberapa detik (*cold start*).
- Fungsi serverless juga punya *cold start* dan batas durasi/ukuran (lihat dokumentasi Vercel Functions). Pengiriman email dilakukan di dalam request, jadi SMTP yang lambat memperpanjang respons.
- Batas paket gratis Vercel/Neon dan harga bisa berubah — periksa halaman pricing resmi sebelum bergantung padanya.
- Domain sendiri: **Project Settings → Domains → Add**, lalu tambahkan domain itu ke `DJANGO_ALLOWED_HOSTS` dan `DJANGO_CSRF_TRUSTED_ORIGINS` (`https://domainmu`) di Environment Variables, lalu Redeploy.

### 9.7 Masalah umum di Vercel

| Gejala | Penyebab & solusi |
|---|---|
| Halaman "Server Error (500)" | Vercel → **Deployments** → klik deployment → **Logs / Runtime Logs** untuk melihat galat Python-nya. |
| `relation "rooms_room" does not exist` | `migrate` ke Neon belum dijalankan (langkah D) atau dijalankan ke database lain. |
| `DisallowedHost` | domain belum diizinkan: tambahkan ke `DJANGO_ALLOWED_HOSTS` (domain `.vercel.app` sudah otomatis). |
| `CSRF verification failed` | domain kustom belum ada di `DJANGO_CSRF_TRUSTED_ORIGINS`; pastikan juga `DJANGO_DEBUG=0` dan baris `SECURE_PROXY_SSL_HEADER` tidak terhapus. |
| `connection ... SSL ... required` / `no pg_hba.conf entry` | string koneksi tanpa `?sslmode=require`: tambahkan, atau set `DB_SSLMODE=require`. |
| `prepared statement ... does not exist` / galat pooler | pastikan host mengandung `-pooler` (deteksi otomatis) atau set `DB_POOLER=1`. |
| `too many connections` | gunakan string **pooled** untuk aplikasi (variabel `DATABASE_URL`) dan jangan membuka banyak koneksi direct. |
| CSS hilang | pastikan `STATIC_ROOT` masih ada di settings dan lihat **Build Logs** apakah `collectstatic` sukses. |
| Variabel baru tidak terbaca | Redeploy; deployment lama tidak menerima variabel yang baru ditambahkan. |
| Foto profil tidak bisa diunggah | memang dimatikan di Vercel (lihat 9.1). |
