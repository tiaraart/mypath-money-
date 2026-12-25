# Smoke Test Cepat (`curl`) — myPath Money API

Jalankan server lokal terlebih dahulu dari folder `D:\myPath money\backend`:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Set variabel token & base URL:

```bash
export API_URL="http://localhost:8000"
export TOKEN="dev-ingest-token"
```

### 1. Healthcheck
```bash
curl -s "$API_URL/health"
```

### 2. Buat Master Account, Category, dan Siklus Budget Custom
```bash
# Buat akun BCA & GoPay
curl -s -X POST "$API_URL/v1/accounts" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"BCA","account_type":"bank","aliases":["mbca","m-bca"]}'

curl -s -X POST "$API_URL/v1/accounts" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"GoPay","account_type":"ewallet","aliases":["gp"]}'

# Buat kategori Makan
curl -s -X POST "$API_URL/v1/categories" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Makan","kind":"expense","aliases":["makan siang","kopi","ngopi"]}'
```

*(Salin `id` kategori Makan dari response di atas untuk dipakai di `allocations` jika ingin alokasi per kategori.)*

```bash
# Buat siklus budget custom (mis. 25 Nov - 24 Des) dengan threshold custom 70% / 90%
curl -s -X POST "$API_URL/v1/budgets" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "label": "Siklus Des 2026",
    "period_start": "2026-11-25",
    "period_end": "2026-12-24",
    "total_limit": 3000000,
    "warning_threshold_pct": 70,
    "hard_alert_threshold_pct": 90,
    "allocations": []
  }'
```

### 3. Dry-Run (Simulasi Tanpa Simpan DB)
```bash
curl -s -X POST "$API_URL/v1/transactions" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: smoke-001" \
  -H "Content-Type: application/json" \
  -d '{"raw_text":"kopi 25k gopay","source":"ios_shortcut","dry_run":true}'
```

### 4. Submit Transaksi Final + Uji Idempotency Duplicate
```bash
# Request pertama -> 201 Created
curl -i -s -X POST "$API_URL/v1/transactions" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: smoke-001" \
  -H "Content-Type: application/json" \
  -d '{"raw_text":"kopi 25k gopay","source":"ios_shortcut"}'

# Request kedua dengan Idempotency-Key sama -> 200 OK (idempotent_replay: true)
curl -i -s -X POST "$API_URL/v1/transactions" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: smoke-001" \
  -H "Content-Type: application/json" \
  -d '{"raw_text":"kopi 25k gopay","source":"ios_shortcut"}'
```

### 5. Cek Needs Review Inbox & Ringkasan Bulanan
```bash
# Input tanpa akun/kategori -> masuk Needs Review Inbox
curl -s -X POST "$API_URL/v1/transactions" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: smoke-002" \
  -H "Content-Type: application/json" \
  -d '{"raw_text":"beli buku 85rb","source":"ios_shortcut"}'

# List Needs Review Inbox
curl -s "$API_URL/v1/transactions?needs_review=true" \
  -H "Authorization: Bearer $TOKEN"

# Ringkasan bulanan (burn rate, safe_daily_spend, progress per pos)
curl -s "$API_URL/v1/summary" \
  -H "Authorization: Bearer $TOKEN"
```

### 6. Koreksi (`PATCH`) & Soft-Delete (`DELETE`)
```bash
# Ganti <TX_ID> dengan UUID transaksi
curl -s -X PATCH "$API_URL/v1/transactions/<TX_ID>" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"merchant":"Gramedia","needs_review":false}'

curl -s -X DELETE "$API_URL/v1/transactions/<TX_ID>" \
  -H "Authorization: Bearer $TOKEN"
```
