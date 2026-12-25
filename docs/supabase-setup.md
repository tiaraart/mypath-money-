# Panduan & Catatan Integrasi Supabase — myPath Money

Dokumen ini mencatat langkah lengkap menyambungkan backend **FastAPI + SQLAlchemy 2.0 + Alembic** ke **Supabase PostgreSQL**, lengkap dengan penjelasan teknis di setiap langkahnya.

---

## 1. Membuat Project di Supabase
1. Login ke [supabase.com](https://supabase.com) → klik **New Project**.
2. Isi **Project name** (mis. `mypath-money`).
3. Buat **Database Password** yang kuat → klik **Copy** dan simpan di tempat aman (password hanya ditampilkan sekali saat pembuatan).
4. Pilih **Region** terdekat: **Asia-Pacific** / **Southeast Asia (Singapore)** (atau **Auto**).
5. Klik **Create new project** dan tunggu ~1–2 menit sampai provisioning selesai.

---

## 2. Membuat Skema Tabel (6 Tabel Inti)
1. Buka menu **SQL Editor** di sidebar kiri Supabase → klik **New query**.
2. Salin seluruh isi file `backend/migrations/001_init_schema.sql` dan paste ke editor.
3. Klik **Run** hingga muncul `Success. No rows returned`.
4. Buka menu **Table Editor** dan pastikan 6 tabel berikut sudah terbentuk:
   - `accounts`
   - `categories`
   - `monthly_budgets`
   - `budget_allocations`
   - `raw_inputs`
   - `transactions`

---

## 3. Mengambil & Menyesuaikan Connection String
1. Klik tombol **Connect** di bagian atas dashboard Supabase.
2. Pilih tab **Direct (Connection string)** → pilih **Session pooler** → salin URI-nya.
3. Lakukan **3 penyesuaian wajib** pada URI tersebut:

| Bagian URI | Sebelum | Sesudah | Alasan Teknis |
| :--- | :--- | :--- | :--- |
| **Driver prefix** | `postgresql://` | `postgresql+psycopg://` | Memberi tahu SQLAlchemy memakai driver `psycopg` (v3) dari `requirements.txt`, bukan `psycopg2`. |
| **Port pooler** | `:6543` | `:5432` | Port `5432` pada host `*.pooler.supabase.com` adalah **Session pooler**: mendukung jaringan **IPv4** (Wi-Fi rumah/Render) sekaligus aman untuk *prepared statements* & Alembic. |
| **SSL mode** | *(kosong)* | `?sslmode=require` | Memaksa koneksi terenkripsi SSL/TLS antara backend dan Supabase. |

**Contoh format final:**
```text
postgresql+psycopg://postgres.<PROJECT_REF>:<PASSWORD>@aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres?sslmode=require
```

---

## 4. Menyimpan Konfigurasi di `backend/.env`
1. Salin template `.env.example` menjadi `.env` di folder `backend/` (via PowerShell agar tidak menjadi `.env.txt`):
   ```powershell
   cd "D:\myPath money\backend"
   Copy-Item .env.example .env
   notepad .env
   ```
2. Isi konfigurasi berikut lalu simpan:
   ```env
   DATABASE_URL=postgresql+psycopg://postgres.<PROJECT_REF>:<PASSWORD>@aws-1-ap-southeast-2.pooler.supabase.com:5432/postgres?sslmode=require
   INGEST_TOKEN=token-rahasia-kamu-sendiri
   APP_TIMEZONE=Asia/Jakarta
   CORS_ORIGINS=http://localhost:5173
   ```
3. **Catatan keamanan:** File `.env` sudah terdaftar di `.gitignore`, sehingga kredensial database dan `INGEST_TOKEN` tidak akan pernah ikut ter-upload ke GitHub.

---

## 5. Sinkronisasi Alembic & Menjalankan Backend
Dari folder `D:\myPath money\backend`:

```powershell
# 1. Tandai versi migrasi Alembic (karena tabel sudah dibuat lewat SQL Editor)
.\.venv\Scripts\alembic.exe stamp head

# (Alternatif: jika belum menjalankan SQL Editor, gunakan `alembic upgrade head`)

# 2. Jalankan server backend FastAPI
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

---

## 6. Verifikasi End-to-End
1. Jalankan frontend (`cd "D:\myPath money\frontend"` → `npm run dev`) lalu buka `http://localhost:5173`.
2. Di layar **Unlock**, masukkan `API Base URL` (`http://localhost:8000`) dan `INGEST_TOKEN` yang sesuai dengan `backend/.env`.
3. Buka tab **Pengaturan**, tambahkan minimal 1 **Akun** dan 1 **Kategori**.
4. Cek **Table Editor** di Supabase → pastikan baris baru langsung muncul di tabel `accounts` & `categories`.
