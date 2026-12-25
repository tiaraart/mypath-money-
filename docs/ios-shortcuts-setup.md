# Panduan Setup & Verifikasi iPhone Shortcuts — myPath Money

Input utama myPath Money dirancang berjalan langsung dari **aplikasi Shortcuts bawaan iPhone** (tanpa Xcode, tanpa MacBook, cukup 1 prompt teks bebas).

---

## 1. Persiapan Sebelum Membuat Shortcut

1. Pastikan backend sudah online di HTTPS (mis. `https://mypath-money-api.onrender.com`) dan `GET /health` mengembalikan `{"status":"ok"}`.
2. Buka Web Dashboard PWA di Safari iPhone → buka tab **Pengaturan** → buat minimal:
   - Akun (mis. `BCA` dengan aliases `mbca, m-bca`; `GoPay` dengan aliases `gp`; `Cash` dengan aliases `tunai`).
   - Kategori (mis. `Makan` dengan aliases `makan siang, kopi, ngopi, jajan`; `Transport` dengan aliases `ojol, gojek, grab, bensin`).
   - 1 Siklus Budget Custom aktif (tanggal mulai–akhir + threshold warning & hard alert).
3. Siapkan `INGEST_TOKEN` yang sama dengan env var backend.

---

## 2. Shortcut Utama: "Catat Pengeluaran" (1 Prompt Teks Bebas)

Buka aplikasi **Shortcuts** di iPhone → ketuk **`+`** → beri nama **`Catat Uang`**, lalu susun aksi berikut berurutan:

1. **Ask for Input**
   - Input Type: `Text`
   - Prompt: `Catat transaksi (mis. kopi 25k gopay)`
2. **Current Date** (Date)
3. **Format Date**
   - Date: `Current Date`
   - Date Format: `Custom` → `yyyyMMddHHmmss`
4. **Random Number**
   - Between `1000` and `9999`
5. **Text** *(untuk membuat `Idempotency-Key` unik)*
   - Isi: `ios-[Formatted Date]-[Random Number]`
   - *(Opsional: rename variabel ini jadi `IdemKey`)*
6. **Get Contents of URL**
   - URL: `https://<API_URL>/v1/transactions`
   - Method: `POST`
   - Headers:
     - `Authorization`: `Bearer <INGEST_TOKEN>`
     - `Idempotency-Key`: `[Text (IdemKey)]`
     - `Content-Type`: `application/json`
   - Request Body: `JSON`
     - `raw_text` (Text): `[Provided Input]`
     - `source` (Text): `ios_shortcut`
     - `dry_run` (Boolean): `false`
7. **Get Dictionary from Input** *(otomatis membaca JSON response dari aksi #6)*
8. **Get Dictionary Value**
   - Key: `parsed.amount` → simpan sebagai `Nominal`
9. **Get Dictionary Value**
   - Key: `budget_impact.overall.status_after` → simpan sebagai `StatusBudget`
10. **Get Dictionary Value**
    - Key: `budget_impact.safe_daily_spend_after` → simpan sebagai `SafeDaily`
11. **Get Dictionary Value**
    - Key: `parsed.needs_review` → simpan sebagai `NeedsReview`
12. **Show Notification**
    - Title: `Tersimpan: Rp [Nominal]`
    - Body: `Budget: [StatusBudget] · Aman/hr: Rp [SafeDaily] · Review: [NeedsReview]`

> **Tips akses super cepat di iPhone:**
> - Pasang Shortcut `Catat Uang` di **Lock Screen Widget**, **Control Center**, atau **Action Button / Back Tap** (Settings → Accessibility → Touch → Back Tap → Double Tap → `Catat Uang`).

---

## 3. Shortcut Opsional: "Simulasi Belanja (Dry-Run)"

Jika kamu ingin cek dampak ke budget **sebelum** benar-benar belanja:
1. Duplikat Shortcut `Catat Uang` → beri nama **`Cek Budget`**.
2. Ubah field JSON `dry_run` menjadi **`true`**.
3. Ubah notifikasi menjadi **Show Alert** dengan judul `Simulasi: Rp [Nominal]` dan isi `Status: [StatusBudget] · Aman/hr setelah beli: Rp [SafeDaily]`.
4. Karena `dry_run: true`, API **tidak** menulis ke database dan **tidak** mengonsumsi `Idempotency-Key`.

---

## 4. Install Web Dashboard sebagai PWA di iPhone

1. Buka URL Web Dashboard (mis. `https://mypath-money.vercel.app`) di **Safari** iPhone.
2. Ketuk tombol **Share** (ikon kotak + panah ke atas) → pilih **Add to Home Screen**.
3. Buka ikon **myPath** dari Home Screen → masukkan `API Base URL` & `INGEST_TOKEN` di layar Unlock (hanya perlu sekali; tersimpan di `localStorage`).

---

## 5. Checklist Verifikasi di iPhone

Lakukan 5 uji singkat ini setelah deploy agar yakin seluruh alur bekerja:

- [ ] **Uji 1 — Input lengkap:** jalankan Shortcut dengan `"kopi 25k gopay"` → notifikasi muncul `Rp 25000`, `Review: false`, dan transaksi langsung tampil di tab **Transaksi** & memotong budget di tab **Ringkasan**.
- [ ] **Uji 2 — Input tanpa kategori/akun (`Needs Review`):** jalankan Shortcut dengan `"beli kabel 45rb"` → `Review: true`, muncul badge merah di tab **Inbox**, lalu lengkapi kategori & akun secara inline → badge hilang & masuk ke hitungan pos kategori.
- [ ] **Uji 3 — Input tanpa nominal (gagal parse):** jalankan Shortcut dengan `"beli kopi bca"` → API membalas `422`, tidak ada transaksi kosong yang tercipta, dan raw input tetap tercatat di `raw_inputs` (`parse_status='failed'`).
- [ ] **Uji 4 — Simulasi (`dry_run: true`):** jalankan Shortcut `Cek Budget` dengan nominal besar (mis. `"makan 900k bca"`) → status `warning`/`hard_alert`/`overshoot` terlihat di alert, tapi tidak ada transaksi baru di Dashboard.
- [ ] **Uji 5 — Soft-delete:** hapus transaksi uji dari tab **Transaksi** → hilang dari daftar & budget kembali seperti semula.
