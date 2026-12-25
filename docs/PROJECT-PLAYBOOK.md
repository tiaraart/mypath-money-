# Software Engineering Playbook — Cara Membangun Proyek dari Nol

Dokumen ini merangkum pola kerja bertahap yang digunakan saat membangun **myPath Money**, sekaligus menjadi panduan universal yang bisa dipakai ulang untuk proyek perangkat lunak lainnya.

---

## 1. Studi Kasus: Tahapan yang Dilakukan di myPath Money

Alih-alih langsung membuat tampilan (UI) atau menulis semua kode sekaligus, proyek dibangun dari **pondasi paling kritis ke lapisan paling luar**:

### Fase 0 — Klarifikasi & Kunci Keputusan Arsitektur
Sebelum menulis 1 baris kode, kunci dulu keputusan yang paling mahal jika diubah di tengah jalan:
- Pola input utama (teks bebas penuh dari iPhone Shortcuts).
- Aturan penanganan input tidak lengkap/ambigu (nominal wajib → `422` + log audit; kategori/akun kosong → tetap simpan dengan `needs_review = true`).
- Aturan domain utama (siklus budget tanggal custom + threshold `warning` & `hard_alert` custom).
- Mekanisme autentikasi (single `INGEST_TOKEN`) dan stack frontend (React + Vite + TypeScript + PWA, palet 2 warna minimalis).
- Catat seluruh keputusan di `docs/ARCHITECTURE.md` sebagai kompas kerja.

### Fase 1 — Pondasi Repo & Skema Database
- Buat struktur folder monorepo yang rapi (`backend/`, `frontend/`, `docs/`), `.gitignore`, dan `.env.example`.
- Desain tabel inti beserta aturan keras di level database:
  - **Idempotency guard:** `UNIQUE` pada `raw_inputs.idempotency_key` & partial unique index pada `transactions.idempotency_key`.
  - **Pemisahan audit trail:** `raw_inputs` (data mentah, tidak pernah diubah) vs `transactions` (data olahan yang bisa dikoreksi).
  - **Soft-delete:** kolom `deleted_at` agar data finansial tidak pernah hilang permanen karena salah klik.
- **Verifikasi fase:** jalankan `alembic upgrade head` dan pastikan seluruh tabel serta index terbentuk bersih.

### Fase 2 — Backend Core dengan Pemisahan Layer
Pisahkan kode backend berdasarkan tanggung jawab:
- `routers/` — menerima HTTP request, memeriksa autentikasi (`Bearer` token), dan mengembalikan response.
- `schemas.py` — kontrak validasi input/output (Pydantic).
- `services/parser.py` & `services/budget_engine.py` — **fungsi murni (pure functions)** tanpa ketergantungan ke database atau framework HTTP.
- `services/transactions.py` — orkestrator yang menghubungkan parser, budget engine, dan transaksi database.
- **Verifikasi fase:** pastikan aplikasi bisa di-import dan seluruh endpoint muncul di schema OpenAPI.

### Fase 3 — Unit Test, Integration Test, & Smoke Test
- Tulis test otomatis (`pytest`) menggunakan SQLite in-memory agar eksekusi cepat (< 1 detik).
- Uji skenario normal **dan** edge cases:
  - Duplikasi `Idempotency-Key` (`201` → replay `200`).
  - Simulasi `dry_run=true` tidak menulis DB dan tidak mengonsumsi key.
  - Parsing format angka Indonesia (`k`, `rb`, `jt`, `1,5jt`, `Rp 150.000`).
  - Batas threshold (`699.999` vs `700.000` dari `1.000.000`) — test inilah yang langsung menangkap bug pembulatan floating-point sebelum masuk produksi.
  - `PATCH` auto-clear `needs_review` tanpa mengubah `raw_inputs`, dan `DELETE` soft-delete.
- Siapkan contoh `curl` di `docs/smoke-test-curl.md` untuk uji manual cepat.

### Fase 4 — Web Dashboard MVP (UI Tipis di Atas API Matang)
- Bangun UI setelah kontrak API dan test-nya 100% hijau.
- Kumpulkan seluruh pemanggilan API dalam 1 client typed (`src/api/client.ts`) lengkap dengan auto-attach token dan auto-generate `Idempotency-Key`.
- Fokus ke alur utama terlebih dahulu (Ringkasan, Needs Review Inbox, Transaksi + Simulasi Dry-Run, Pengaturan master data & siklus custom).
- **Verifikasi fase:** jalankan `tsc -b && vite build` sampai 0 error dan aset PWA (`manifest.webmanifest`, `sw.js`) terbentuk.

### Fase 5 — Integrasi Klien Akhir & Deployment
- Siapkan checklist environment variables, CORS, antisipasi cold start, serta panduan verifikasi end-to-end (iPhone Shortcuts & PWA install).

---

## 2. Playbook Universal untuk Proyek Baru Apa Pun

Setiap kali kamu mendapat proyek baru (aplikasi kasir, inventaris, SaaS, tugas kuliah, atau proyek freelance), ikuti 7 langkah berurutan ini:

| Langkah | Fokus Utama | Pertanyaan Kunci yang Harus Dijawab |
| :--- | :--- | :--- |
| **1. Klarifikasi Scope** | Tentukan user, alur utama MVP, dan batasan keras. | *"Fitur apa yang wajib ada di versi 1? Kesalahan apa yang TIDAK boleh terjadi?"* |
| **2. Desain Data Model** | Rancang tabel, relasi, `UNIQUE` constraint, dan index dulu. | *"Data apa yang harus disimpan mentah? Mana yang butuh soft-delete atau idempotency?"* |
| **3. Setup Repo & Migrasi** | Buat struktur folder, `.env.example`, `.gitignore`, dan migrasi DB awal. | *"Bisakah database dibangun ulang dari nol hanya dengan 1 perintah?"* |
| **4. Tulis Core Logic Murni** | Pisahkan rumus/aturan bisnis dari framework web dan database. | *"Bisakah logika inti ini dites tanpa menyalakan server web?"* |
| **5. Bungkus dengan API** | Buat endpoint REST, validasi kontrak input/output, auth, dan status HTTP yang jelas (`200`, `201`, `401`, `404`, `422`). | *"Apakah kontrak JSON-nya jelas jika dipanggil klien lain (HP, web, bot)?"* |
| **6. Tulis Test & Smoke Test** | Uji kasus normal + edge cases (duplikat, input cacat, nilai batas). | *"Apa yang terjadi jika user klik 2x atau internet putus di tengah jalan?"* |
| **7. Bangun UI MVP & Deploy** | Buat UI sederhana yang menutup alur utama, lalu siapkan env vars, CORS, dan panduan deploy. | *"Bisakah user menyelesaikan tugas utamanya tanpa menyentuh terminal?"* |

---

## 3. Prinsip Arsitektur yang Wajib Dijaga

1. **Verifikasi di setiap akhir fase, bukan di akhir proyek.**
   Jangan menulis puluhan file sekaligus baru dites di akhir. Verifikasi kecil di tiap fase membuat bug cepat ketemu dan murah diperbaiki.
2. **Pisahkan logika bisnis dari framework & UI.**
   Jika suatu saat kamu ingin mengganti tampilan (mis. Web → Flutter) atau menambah kanal input (mis. iPhone Shortcut → Bot Telegram), modul logika inti (`parser`, `engine`) tetap bisa dipakai ulang tanpa ditulis ulang.
3. **Lindungi data dari kesalahan manusia & gangguan jaringan.**
   - Gunakan `Idempotency-Key` untuk mencegah data ganda saat jaringan tidak stabil.
   - Gunakan `soft-delete` (`deleted_at`) untuk mencegah kehilangan data penting secara permanen.
   - Pisahkan data mentah (`raw_inputs`) dari data terstruktur (`transactions`) agar histori asli selalu bisa diaudit.
4. **Dokumentasikan keputusan desain.**
   Catat *alasan* di balik pilihan teknis (bukan hanya kodenya), agar proyek mudah dilanjutkan di masa depan.
