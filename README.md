# Tepatin

Website untuk **mencocokkan jadwal kelompok** (UKM, ekskul, circle pertemanan).
Admin membuat room, anggota masuk dengan token 6 digit (atau tautan undangan), tiap
anggota mencentang tanggal yang ia bisa hadir, sistem menghitung jumlahnya, dan begitu
cukup, admin menekan **Adakan Kegiatan** — semua anggota langsung dapat notifikasi
(pop-up + email).

Dibuat **hanya dengan HTML, CSS, Python, dan Django** (tanpa JavaScript, tanpa framework CSS).
Database: **PostgreSQL**. Tampilan: tema gelap dengan sidebar kiri.

> Penjelasan **setiap file dan baris kode**, alur koneksi ke PostgreSQL/pgAdmin 4, cara create/update/delete data beserta relasinya,
> dan **deployment Vercel + Neon** ada di **`PANDUAN_KODE.md`**.

---

## 1. Alur sistem

```
Create room ─► Pilih tanggal ─► Hitung otomatis ─► Adakan Kegiatan ─► Notifikasi semua member
  (admin)        (tiap member)      (server)           (admin)          (pop-up + email)
```

1. **Create room** — klik *Create room* (Home) atau *Create New Room* (halaman Rooms): isi nama, tujuan (opsional),
   dan batas minimal hadir (default 50%). Pembuat otomatis jadi **admin** dan **member**, lalu masuk ke kalender.
2. **Gabung** — member memasukkan token 6 digit, atau membuka **tautan undangan** (`/rooms/join/<token>/`) lalu menekan *Ya, gabung*.
3. **Pilih tanggal** — centang tanggal yang bisa dihadiri, klik *Simpan tanggalku*.
4. **Hitung** — server menghitung jumlah member per tanggal dan membandingkannya dengan batas kuorum.
5. **Adakan Kegiatan** — admin memilih tanggal yang "siap diadakan" di panel *Admin Actions* lalu menekan tombolnya.
6. **Notifikasi** — semua member menerima pop-up "Kabar baru" dan email (kecuali yang mematikan saklar *Email notifications* di Dashboard).
   Jika admin membatalkan tanggal yang sudah fix, member diberi tahu lagi.

## 2. Arti tampilan tanggal

| Tampilan kotak | Arti | Sumber status |
|---|---|---|
| Abu polos | Belum ada yang memilih | jumlah pilihan = 0 |
| Garis **kuning** | Belum cukup | jumlah < batas kuorum |
| Garis **hijau** | Siap diadakan, menunggu approval | jumlah ≥ batas kuorum |
| **Hijau penuh** | Disetujui admin | `Meeting.status = approved` |
| **Merah penuh** | Dibatalkan admin | `Meeting.status = cancelled` |
| Latar **biru/indigo** + titik biru | Tanggal yang **kamu** centang | checkbox `:checked` (CSS) |

Angka kecil di kotak (mis. `4/8`) = jumlah yang hadir / jumlah anggota. Garis tepi **tetap berwarna status**
walau kamu mencentangnya, sehingga status tanggal tidak hilang.

**Rumus kuorum** (bilangan bulat, tanpa galat pembulatan):

```
minimal hadir = ceil(quorum_percent × jumlah_member / 100)
cukup         = jumlah_hadir ≥ minimal hadir
```

Contoh: 4 member, 50% → minimal 2. 3 member, 50% → 1,5 dibulatkan ke atas → 2.

## 3. Struktur proyek

```
tepatin/
├── manage.py
├── PANDUAN_KODE.md           # penjelasan setiap file, koneksi database, CRUD, Vercel
├── requirements.txt          # Django, psycopg (PostgreSQL), Pillow, whitenoise, gunicorn
├── .env.example              # contoh konfigurasi → salin menjadi .env
├── env/                      # (dibuat sendiri) virtual environment; diaktifkan dengan env\Scripts\activate
├── config/                   # pengaturan proyek (settings.py, urls.py, wsgi.py)
├── accounts/                 # Profile (foto + saklar email), register, dashboard
├── rooms/
│   ├── models.py             # Room, Membership, Availability, Meeting, Notification
│   ├── services.py           # logika: grid kalender, kandidat tanggal, kuorum, notifikasi
│   ├── views.py              # home, rooms, kalender, simpan tanggal, aksi admin, notifikasi
│   ├── context_processors.py # banner Home + lencana & pop-up notifikasi untuk semua halaman
│   └── tests.py              # tes otomatis
├── templates/                # HTML (base + sidebar, accounts/, rooms/, includes/)
└── static/
    ├── css/style.css         # seluruh tampilan (CSS murni, tema gelap)
    └── img/banner.jpg        # wallpaper banner Home (placeholder)
```

`views.py` tipis (terima request → panggil logika → pilih template); `services.py` berisi logika yang mudah dites.

## 4. Model data

| Model | Isi | Aturan penting |
|---|---|---|
| `Room` | nama, tujuan, token, admin, `quorum_percent` | token unik 6 digit, dibuat otomatis |
| `Membership` | room + user | unik per (room, user) |
| `Availability` | room + user + tanggal | unik per (room, user, tanggal); index (room, tanggal) |
| `Meeting` | room + tanggal + status | unik per (room, tanggal); tidak ada baris = belum diputuskan |
| `Notification` | user, room, pesan, sudah dibaca? | sumber pop-up & halaman Notifications |
| `Profile` | user, foto, `email_notifications` | dibuat otomatis oleh signal |

## 5. Daftar route

| URL | Siapa | Fungsi |
|---|---|---|
| `/` | semua | Home: banner, Create room, gabung dengan token |
| `/rooms/` | login | Daftar room (card) + Create New Room |
| `/rooms/<id>/` | anggota | Kalender, kandidat tanggal, panel samping |
| `/rooms/create/` · `/rooms/join/` | login, POST | Buat room · gabung via token |
| `/rooms/join/<token>/` | login | Konfirmasi gabung (tautan undangan) |
| `/rooms/<id>/availability/` | anggota, POST | Simpan pilihan tanggal sebulan |
| `/rooms/<id>/meeting/` · `/rooms/<id>/meeting/<tanggal>/` | **admin**, POST | Adakan Kegiatan (dropdown) · batalkan / buka kembali (per baris) |
| `/rooms/notifications/` | login | Riwayat notifikasi |
| `/rooms/notifications/read/` | login, POST | Tandai dibaca |
| `/dashboard/` | login | Akun, Account Settings, agenda yang sudah fix |
| `/accounts/register/` · `login/` · `logout/` | – | Daftar, masuk, keluar |
| `/admin/` | superuser | Panel admin bawaan Django |

## 6. Key points desain

**Tanpa JavaScript, tetap interaktif.**
- Tanggal = `<input type="checkbox">` yang disamarkan jadi kotak dengan CSS `:checked`; satu form mengirim satu bulan sekaligus.
- *Create room* memakai `<details>` (buka-tutup bawaan HTML); saklar email adalah checkbox bergaya CSS; navigasi bulan = link `?y=2026&m=12`.
- Konsekuensi: jam di panel *Time* adalah **waktu server saat halaman dimuat** (WIB), bukan jam berdetik. Kode QR undangan juga tidak dibuat (perlu library tambahan); tautan dan token tersedia sebagai gantinya.

**Efisien.** Kalender sebulan = 3 query; daftar kandidat = 2 query; simpan tanggal hanya menulis selisih (`bulk_create` + satu `delete`);
notifikasi memakai `bulk_create` dan `send_mass_mail` (satu koneksi SMTP); daftar room memakai `annotate(..., distinct=True)`;
koneksi PostgreSQL dipakai ulang (`CONN_MAX_AGE`); index pada `(room, date)` dan `(user, is_read)`.

**Aman.** Semua aksi yang mengubah data hanya menerima **POST** + **CSRF**; non-member mendapat **404**, non-admin yang mencoba
memutuskan tanggal mendapat **403**; tanggal yang dikirim browser disaring ke `editable_dates`; kuorum diperiksa ulang di server saat approve;
token dari modul `secrets`; membuka tautan undangan tidak mengubah data (harus menekan tombol); redirect dicek (anti open-redirect);
rahasia dari `.env`; cookie `Secure` saat `DJANGO_DEBUG=0`.

**Konsisten.** Approve & simpan tanggal dalam `transaction.atomic()`; notifikasi dikirim lewat `transaction.on_commit`.
Gagal kirim email tidak membatalkan approval; pop-up tetap muncul.

---

## 7. Menyiapkan lingkungan (Windows)

> **Dua hal berbeda yang sering tertukar:**
> `env\` = **folder virtual environment** (tempat Python & library proyek ini, diaktifkan dengan `env\Scripts\activate`).
> `.env` = **file** berisi pengaturan rahasia (password database, dll.) yang dibaca `settings.py`.
> Keduanya berada di folder proyek yang sama (sejajar dengan `manage.py`).

1. Pasang **Python 3.12** dari python.org (centang **Add python.exe to PATH**), **VS Code**, dan **Git**.
2. Ekstrak proyek, mis. ke `C:\Users\NAMAMU\Projects\tepatin`. Di VS Code: **File → Open Folder** → pilih folder `tepatin`, lalu **Terminal → New Terminal**.
3. Buat dan aktifkan virtual environment bernama `env`:
   ```
   python -m venv env
   env\Scripts\activate
   ```
   Tanda berhasil: prompt diawali `(env)`. Untuk keluar: `deactivate`.
   Jika PowerShell menolak (*running scripts is disabled*): jalankan sekali `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, lalu ulangi.
   (Punya folder `.venv` dari versi sebelumnya? Hapus saja.)
4. Di VS Code: `Ctrl+Shift+P` → **Python: Select Interpreter** → pilih `.\env\Scripts\python.exe`.
5. Pasang library: `pip install -r requirements.txt`

## 8. Menghubungkan PostgreSQL (Windows)

### 8.1 Pasang PostgreSQL
1. Buka <https://www.postgresql.org/download/windows/> → **Download the installer** (dari EDB) → pilih versi terbaru → unduh dan jalankan.
2. Biarkan komponen terpilih: *PostgreSQL Server*, *pgAdmin 4*, *Command Line Tools* (Stack Builder tidak perlu).
3. Saat diminta **password untuk superuser `postgres`**: isi dan **catat**. Port biarkan `5432`, locale default.
4. Selesai. Di akhir, hilangkan centang *Stack Builder* lalu **Finish**.

### 8.2 Buat user dan database untuk Tepatin
Disarankan memakai user khusus (bukan `postgres`). Pilih salah satu cara:

**Cara A — pgAdmin 4 (klik-klik):**
1. Buka **pgAdmin 4** dari Start Menu (isi master password pgAdmin bila diminta).
2. Panel kiri: klik **Servers → PostgreSQL 18** (angka mengikuti versimu), masukkan password `postgres`.
3. Klik kanan **Login/Group Roles → Create → Login/Group Role…**
   - tab *General* → Name: `tepatin_user`
   - tab *Definition* → Password: (buat password)
   - tab *Privileges* → **Can login?** Yes, **Create databases?** Yes → **Save**
4. Klik kanan **Databases → Create → Database…** → Database: `tepatin`, Owner: `tepatin_user` → **Save**.

**Cara B — SQL Shell (psql):** Start Menu → **SQL Shell (psql)** → tekan Enter untuk Server/Database/Port/Username (default), masukkan password `postgres`, lalu:
```sql
CREATE USER tepatin_user WITH PASSWORD 'GANTI_PASSWORD' CREATEDB;
CREATE DATABASE tepatin OWNER tepatin_user;
\q
```
(`CREATEDB` diperlukan agar `python manage.py test` bisa membuat database uji sementara.)

### 8.3 Isi file `.env`
Di terminal (dengan `(env)` aktif): `copy .env.example .env`, buka `.env` di VS Code, lalu isi:
```
DB_NAME=tepatin
DB_USER=tepatin_user
DB_PASSWORD=password_yang_tadi_kamu_buat
DB_HOST=localhost
DB_PORT=5432
```
Cara kerja: `config/settings.py` membaca `.env` dan menyusun `DATABASES` untuk PostgreSQL lewat driver **psycopg 3**
(`psycopg[binary]` di `requirements.txt`, jadi tidak perlu compiler).

### 8.4 Buat tabel dan jalankan
```
python manage.py makemigrations accounts rooms
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Jika `migrate` selesai tanpa error, koneksi PostgreSQL berhasil. Buka <http://127.0.0.1:8000/>.
(Pernah menjalankan `makemigrations` dengan versi lama? Tidak masalah: Django akan membuat migrasi lanjutan `0002`.)

Melihat isi database: pgAdmin → **Databases → tepatin → Schemas → public → Tables** → klik kanan tabel (mis. `rooms_room`) → **View/Edit Data → All Rows**.

### 8.5 Masalah umum PostgreSQL

| Pesan / gejala | Penyebab & solusi |
|---|---|
| `connection refused` / `could not connect to server` | Layanan PostgreSQL belum jalan: tekan `Win+R` → `services.msc` → cari `postgresql-x64-…` → **Start**. Cek juga `DB_HOST`/`DB_PORT`. |
| `password authentication failed for user` | `DB_USER`/`DB_PASSWORD` di `.env` tidak cocok dengan yang dibuat di langkah 8.2. |
| `database "tepatin" does not exist` | Database belum dibuat (langkah 8.2) atau `DB_NAME` salah ketik. |
| `permission denied to create database` saat `manage.py test` | User belum punya hak `CREATEDB`: di psql jalankan `ALTER USER tepatin_user CREATEDB;` |
| `ModuleNotFoundError: No module named 'psycopg'` | Virtual environment belum aktif, atau belum `pip install -r requirements.txt`. |
| `.env` tidak terbaca | File harus bernama persis `.env` (bukan `.env.txt`) dan sejajar dengan `manage.py`. |
| Ingin mencoba tanpa PostgreSQL dulu | Tambahkan `DB_ENGINE=sqlite3` di `.env`. |

## 9. Konfigurasi (`.env`)

| Variabel | Fungsi | Default |
|---|---|---|
| `DJANGO_SECRET_KEY` | kunci rahasia (**wajib diganti** di server) | kunci dev |
| `DJANGO_DEBUG` | `1` = mode belajar, `0` = production | `1` |
| `DJANGO_ALLOWED_HOSTS` | domain yang diizinkan, pisah koma | `localhost,127.0.0.1` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | origin HTTPS situs | kosong |
| `DB_NAME` `DB_USER` `DB_PASSWORD` `DB_HOST` `DB_PORT` | sambungan PostgreSQL | `tepatin` `postgres` – `localhost` `5432` |
| `DATABASE_URL` | cara ringkas di hosting: `postgres://user:pass@host:5432/nama` (menimpa `DB_*`) | kosong |
| `DB_SSLMODE` | mis. `require` untuk database cloud | kosong |
| `DB_ENGINE` | `sqlite3` untuk mencoba tanpa PostgreSQL | PostgreSQL |
| `DB_POOLER` | `1` jika memakai connection pooler (host `-pooler` Neon terdeteksi otomatis) | otomatis |
| `DB_CONN_MAX_AGE` | detik koneksi dipakai ulang (`0` = tutup tiap request) | `60` |
| `AVATAR_UPLOAD_ENABLED` | `1`/`0` unggah foto profil | `1` (otomatis `0` di Vercel) |
| `DJANGO_BEHIND_PROXY` | `1` jika di balik proxy HTTPS selain Vercel | kosong |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | pengiriman email | dicetak di terminal |

Membuat `SECRET_KEY`: `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`

**Mengganti wallpaper banner Home:** taruh gambar di `static/img/`, lalu ubah `HOME_BANNER = "img/namafilemu.jpg"` di `config/settings.py`.

Jalankan tes: `python manage.py test` (semua harus OK).
Mencoba alur penuh sendirian: satu jendela biasa + satu *incognito*, daftar dua akun, buat room di akun pertama, gabung di akun kedua,
pilih tanggal di keduanya, lalu *Adakan Kegiatan* dari akun admin.

## 10. Deployment (Vercel + Neon PostgreSQL)

Ringkasan (langkah rinci dengan alasan tiap langkah ada di **`PANDUAN_KODE.md` Bagian 9**):

1. **Commit migrasi & push ke GitHub:** `python manage.py makemigrations accounts rooms`, lalu `git add .`, `git commit`, `git push`
   (folder `*/migrations/` **wajib** ikut ter-commit).
2. **Vercel:** vercel.com → *Add New… → Project* → *Import* repo → di *Environment Variables* isi `DJANGO_SECRET_KEY` (baru) dan `DJANGO_DEBUG=0`
   (+ `EMAIL_*` bila perlu) → **Deploy**. Tidak perlu `vercel.json`: Vercel mendeteksi `manage.py`/`WSGI_APPLICATION` dan menjalankan `collectstatic` otomatis.
3. **Neon:** di proyek Vercel → tab **Storage → Create Database → Neon** → pilih paket/region → **Connect Project**. `DATABASE_URL` terisi otomatis.
4. **Buat tabel dari komputermu** (Vercel serverless tidak punya terminal): ambil string koneksi *direct* di Neon Console (**Connect**, matikan *Connection pooling*), lalu
   ```powershell
   $env:DATABASE_URL = "postgresql://USER:PASSWORD@ep-xxxx.region.aws.neon.tech/neondb?sslmode=require"
   python manage.py migrate
   python manage.py createsuperuser
   Remove-Item Env:DATABASE_URL
   ```
5. **Redeploy** (Deployments → ⋯ → Redeploy) agar variabel database terbaca, lalu buka `https://nama-proyek.vercel.app`.

Perilaku otomatis di Vercel (`config/settings.py`): domain `.vercel.app` diizinkan, `SECURE_PROXY_SSL_HEADER` diatur, host `-pooler` Neon dikenali, dan **unggah foto profil dimatikan**
(disk Vercel tidak permanen; foto permanen butuh penyimpanan luar). Cek harga dan batas paket gratis Vercel/Neon sebelum bergantung padanya.

Hosting lain (Render, Railway, PythonAnywhere berbayar, VPS): atur `DATABASE_URL` atau `DB_*`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, lalu
`migrate` + `collectstatic`; jalankan dengan `gunicorn config.wsgi`; di balik proxy HTTPS set `DJANGO_BEHIND_PROXY=1`.

## 11. Batasan dan ide pengembangan

- Admin hanya satu orang (pembuat room); belum ada pindah admin atau mengeluarkan anggota; anggota belum bisa keluar sendiri.
- Foto profil lama tidak dihapus dari disk saat diganti.
- Email dikirim sinkron (cukup untuk grup kecil); untuk grup besar pindahkan ke antrean tugas (mis. Celery).
- Belum ada reset kata sandi lewat email (Django menyediakan view bawaannya).
- Kode QR undangan belum ada (perlu library); jam di panel *Time* statis.

## 12. Masalah umum lain

| Gejala | Solusi |
|---|---|
| `ModuleNotFoundError: No module named 'django'` | aktifkan `env\Scripts\activate`, lalu `pip install -r requirements.txt` |
| `no such table` / `relation "..." does not exist` | belum `makemigrations` / `migrate` |
| Tampilan tanpa CSS di server | `STATIC_ROOT` hilang dari settings atau `collectstatic` gagal (cek Build Logs) |
| `CSRF verification failed` di server | isi `DJANGO_CSRF_TRUSTED_ORIGINS=https://domainmu` |
| `DisallowedHost` | tambahkan domain ke `DJANGO_ALLOWED_HOSTS` |
| Foto profil tidak bisa diunggah di Vercel | memang dimatikan (disk tidak permanen) |
