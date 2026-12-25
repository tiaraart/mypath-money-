# Arsitektur & Keputusan Desain — myPath Money

Dokumen ini merangkum keputusan arsitektur yang telah disepakati sebelum implementasi:

1. **Target & Scope:** Single-user, pemakaian pribadi.
2. **Database & Migrasi:**
   - PostgreSQL 15+ (kompatibel Supabase & Neon) dikelola dengan **SQLAlchemy 2.0 + Alembic**.
   - File SQL mentah `backend/migrations/001_init_schema.sql` disediakan sebagai referensi/fallback langsung untuk SQL Editor Supabase/Neon.
   - Unit test menggunakan **SQLite in-memory** berkat tipe kolom cross-dialect (`Uuid`, `JSON/JSONB`, `JSON/ARRAY`).
3. **Kontrak Data Wajib:**
   - **Idempotency:** Header `Idempotency-Key` dijaga dengan `UNIQUE` pada `raw_inputs.idempotency_key` dan partial unique index pada `transactions.idempotency_key`.
   - **Audit Trail Terpisah:** `raw_inputs` menyimpan payload mentah & teks asli dari iPhone Shortcuts tanpa diubah; `transactions` menyimpan entitas finansial terstruktur yang dapat dikoreksi pengguna.
   - **Soft-Delete:** `transactions.deleted_at` (`TIMESTAMPTZ NULL`) — transaksi tidak pernah di-hard-delete oleh endpoint API.
4. **Input Teks Bebas & `Needs Review`:**
   - Input utama: 1 prompt teks bebas di iPhone Shortcut (contoh: `"makan siang 35k gopay"`).
   - Nominal wajib ter-parse; jika gagal -> dicatat ke `raw_inputs` dengan `parse_status='failed'` dan API mengembalikan `422`.
   - Jika kategori atau akun tidak dikenali/ambigu -> transaksi tetap disimpan dengan `category_id` / `account_id` bernilai `NULL`, `needs_review=true`, dan `review_reasons` terisi agar masuk ke **Needs Review Inbox**.
   - `dry_run=true` mengembalikan hasil parsing dan simulasi `budget_impact` tanpa menulis ke DB dan tanpa mengonsumsi `Idempotency-Key`.
5. **Budget Engine:**
   - Siklus budget **custom** (`period_start` s/d `period_end` di `monthly_budgets`, tidak dikunci tanggal 1) dengan timezone default `Asia/Jakarta` (WIB).
   - Threshold `warning_threshold_pct` dan `hard_alert_threshold_pct` dapat dikustomisasi di level siklus (`monthly_budgets`) dan di-override per kategori (`budget_allocations`).
   - Status threshold: `ok`, `warning`, `hard_alert`, `overshoot` (`> 100%`).
6. **Autentikasi & Frontend:**
   - Single token `Bearer <INGEST_TOKEN>` untuk iPhone Shortcut dan Web Dashboard (layar Unlock sederhana -> disimpan di `localStorage`).
   - Frontend: React + Vite + TypeScript + Tailwind CSS + `vite-plugin-pwa`.
