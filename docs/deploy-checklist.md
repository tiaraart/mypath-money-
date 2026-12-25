# Checklist Deploy & Produksi — myPath Money

Panduan ringkas untuk deploy **Database (Supabase / Neon)**, **Backend FastAPI (Render / Railway / Fly.io)**, dan **Frontend PWA (Vercel / Cloudflare Pages)**.

---

## 1. Setup Database PostgreSQL (Supabase / Neon)

1. Buat project PostgreSQL baru di **Neon** atau **Supabase** (pilih region terdekat, mis. `ap-southeast-1` Singapore).
2. Salin connection string PostgreSQL dan pastikan menggunakan driver `psycopg` (`psycopg3`):
   ```text
   postgresql+psycopg://<USER>:<PASSWORD>@<HOST>:5432/<DB_NAME>?sslmode=require
   ```
   *(Catatan: Jika memakai **Supabase Transaction Pooler** port `6543`, gunakan Direct Connection port `5432` saat menjalankan `alembic upgrade head`.)*
3. Jalankan migrasi skema awal dengan salah satu cara berikut:
   - **Cara A (Alembic — direkomendasikan):**
     ```powershell
     $env:DATABASE_URL="postgresql+psycopg://<USER>:<PASSWORD>@<HOST>:5432/<DB_NAME>?sslmode=require"
     .\.venv\Scripts\alembic.exe upgrade head
     ```
   - **Cara B (SQL Editor Supabase / Neon):**
     Salin seluruh isi `backend/migrations/001_init_schema.sql` dan jalankan di SQL Editor.

---

## 2. Checklist Environment Variables

### Backend (`backend/`)
| Variabel | Wajib | Contoh Nilai Produksi | Catatan |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | Ya | `postgresql+psycopg://user:pass@ep-xxx.aws.neon.tech/neondb?sslmode=require` | Wajib pakai `+psycopg` & `sslmode=require` |
| `INGEST_TOKEN` | Ya | `openssl rand -hex 32` (min. 32 karakter acak) | Dipakai oleh iPhone Shortcuts & layar Unlock Dashboard |
| `APP_TIMEZONE` | Ya | `Asia/Jakarta` | Acuan tanggal siklus budget & `safe_daily_spend` |
| `CORS_ORIGINS` | Ya | `https://mypath-money.vercel.app` | Pisahkan dengan koma jika lebih dari satu; **tanpa** trailing slash `/` |

### Frontend (`frontend/`)
| Variabel | Wajib | Contoh Nilai Produksi | Catatan |
| :--- | :---: | :--- | :--- |
| `VITE_API_URL` | Ya | `https://mypath-money-api.onrender.com` | URL default di layar Unlock (**tanpa** trailing slash `/`) |

---

## 3. Checklist Deploy Backend & Frontend

### Backend (FastAPI — Render / Railway / Fly.io)
- **Root Directory:** `backend`
- **Python Version:** `3.11`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/health`

### Frontend (React + Vite PWA — Vercel / Cloudflare Pages)
- **Root Directory:** `frontend`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **SPA Rewrite:** arahkan semua path non-aset ke `/index.html` (otomatis di Cloudflare Pages; di Vercel tambahkan `vercel.json` jika perlu).

---

## 4. Konfigurasi CORS yang Aman

- Di backend (`CORS_ORIGINS`), masukkan **origin persis** domain frontend produksi:
  ```text
  CORS_ORIGINS=https://mypath-money.vercel.app,http://localhost:5173
  ```
- **Jangan** pakai `*` di produksi karena `allow_credentials=True` aktif.
- Pastikan tidak ada garis miring di akhir URL (`https://domain.com`, bukan `https://domain.com/`).
- iPhone Shortcuts memanggil API secara native (bukan browser), jadi **tidak** terkena aturan CORS.

---

## 5. Antisipasi Cold Start (Free Tier Render / Neon)

Pada paket gratis, server backend (mis. Render Free) tidur setelah ~15 menit idle, dan database (mis. Neon Free) auto-suspend setelah ~5 menit idle. Dampaknya: request pertama dari iPhone Shortcut bisa butuh 10–40 detik.

Langkah mitigasi:
1. **Keep-Alive Ping ke `/health` (Paling Efektif):**
   - Buat monitor gratis di **UptimeRobot** atau **cron-job.org** yang melakukan `GET https://<API_URL>/health` setiap **10–14 menit** (cukup aktif di jam bangun, mis. 06:00–23:00 WIB).
   - Endpoint `/health` sangat ringan (tidak menyentuh DB) sehingga menjaga container backend tetap hangat.
2. **Stale DB Connection Protection (Sudah Aktif):**
   - `app/db.py` sudah mengaktifkan `pool_pre_ping=True`, sehingga SQLAlchemy otomatis menyambung ulang jika Neon bangun dari auto-suspend.
3. **Retry Aman di iPhone Shortcuts:**
   - Karena setiap request dari iPhone Shortcut membawa `Idempotency-Key`, jika request pertama timeout saat cold start lalu kamu jalankan ulang dengan key yang sama, backend **tidak akan membuat transaksi ganda**.
