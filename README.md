# myPath Money

Aplikasi **Money Tracking Pribadi** (single-user) dengan input cepat via **iPhone Shortcuts** (teks bebas) dan **Web Dashboard PWA** untuk ringkasan budget, burn rate, `Needs Review Inbox`, dan koreksi transaksi.

## Struktur Monorepo

```text
myPath money/
├── backend/       # FastAPI + SQLAlchemy 2.0 + Alembic (PostgreSQL / Supabase / Neon)
├── frontend/      # React + Vite + TypeScript + Tailwind CSS + PWA
└── docs/          # Arsitektur, playbook, smoke test curl, deploy & iPhone Shortcuts
```

## Status Fase

- [x] **Fase 1** — Repo & Skema DB (ORM SQLAlchemy 2.0, Alembic, Migrasi SQL PostgreSQL)
- [x] **Fase 2** — Ingestion & Budget Engine (Backend API)
- [x] **Fase 3** — Unit Tests & Smoke Test (35 pytest passing + `curl`)
- [x] **Fase 4** — Web Dashboard MVP (PWA 2-warna minimalis)
- [x] **Fase 5** — Panduan iPhone Shortcuts & Deploy

## Dokumentasi

- [Arsitektur & Keputusan Desain](docs/ARCHITECTURE.md)
- [Engineering Playbook (Panduan Membangun Proyek)](docs/PROJECT-PLAYBOOK.md)
- [Panduan & Catatan Integrasi Supabase](docs/supabase-setup.md)
- [Smoke Test Cepat (`curl`)](docs/smoke-test-curl.md)
- [Checklist Deploy (Env Vars, CORS, Cold Start)](docs/deploy-checklist.md)
- [Panduan Setup & Verifikasi iPhone Shortcuts](docs/ios-shortcuts-setup.md)

## Menjalankan Secara Lokal

```powershell
# 1. Backend (Python 3.11)
cd "D:\myPath money\backend"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# 2. Frontend (Node.js)
cd "D:\myPath money\frontend"
npm run dev

# 3. Jalankan Unit & Integration Tests
cd "D:\myPath money\backend"
.\.venv\Scripts\pytest.exe -v
```
