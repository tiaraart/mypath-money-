import { useState, type FormEvent } from 'react'
import { LogOut } from 'lucide-react'
import { api, type Account, type Category, type TxType } from '../api/client'

interface SettingsPageProps {
  accounts: Account[]
  categories: Category[]
  onUpdated: () => void
  onLogout: () => void
}

export function SettingsPage({
  accounts,
  categories,
  onUpdated,
  onLogout,
}: SettingsPageProps) {
  // Account form
  const [accName, setAccName] = useState('')
  const [accType, setAccType] = useState<Account['account_type']>('bank')
  const [accAliases, setAccAliases] = useState('')

  // Category form
  const [catName, setCatName] = useState('')
  const [catKind, setCatKind] = useState<TxType>('expense')
  const [catAliases, setCatAliases] = useState('')

  // Custom Budget Cycle form
  const [budgetLabel, setBudgetLabel] = useState('')
  const [periodStart, setPeriodStart] = useState('')
  const [periodEnd, setPeriodEnd] = useState('')
  const [totalLimit, setTotalLimit] = useState('')
  const [warnPct, setWarnPct] = useState('75')
  const [hardPct, setHardPct] = useState('90')
  const [allocMap, setAllocMap] = useState<Record<string, string>>({})

  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  function parseAliases(input: string): string[] {
    return input
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
  }

  async function handleCreateAccount(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      await api.createAccount({
        name: accName.trim(),
        account_type: accType,
        aliases: parseAliases(accAliases),
      })
      setAccName('')
      setAccAliases('')
      setMessage('Akun berhasil ditambahkan.')
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menambah akun.')
    } finally {
      setBusy(false)
    }
  }

  async function handleCreateCategory(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      await api.createCategory({
        name: catName.trim(),
        kind: catKind,
        aliases: parseAliases(catAliases),
      })
      setCatName('')
      setCatAliases('')
      setMessage('Kategori berhasil ditambahkan.')
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menambah kategori.')
    } finally {
      setBusy(false)
    }
  }

  async function handleCreateBudget(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const allocations = Object.entries(allocMap)
        .map(([category_id, val]) => ({
          category_id,
          allocated_amount: Number(val.replace(/[^\d]/g, '')),
        }))
        .filter((a) => a.allocated_amount > 0)

      await api.createBudget({
        label: budgetLabel.trim(),
        period_start: periodStart,
        period_end: periodEnd,
        total_limit: Number(totalLimit.replace(/[^\d]/g, '')),
        warning_threshold_pct: Number(warnPct),
        hard_alert_threshold_pct: Number(hardPct),
        allocations,
      })
      setBudgetLabel('')
      setTotalLimit('')
      setAllocMap({})
      setMessage('Siklus budget custom berhasil dibuat.')
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal membuat siklus budget.')
    } finally {
      setBusy(false)
    }
  }

  const expenseCategories = categories.filter((c) => c.kind === 'expense')

  return (
    <div className="space-y-4">
      {message && (
        <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
          {error}
        </div>
      )}

      {/* Siklus Budget Custom */}
      <form
        onSubmit={handleCreateBudget}
        className="rounded-xl border border-slate-200 bg-white p-4 space-y-3"
      >
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Buat Siklus Budget Custom</h2>
          <p className="text-xs text-slate-500">
            Atur rentang tanggal (mis. 25 Nov – 24 Des) dan threshold warning/hard alert sesuai kebutuhan.
          </p>
        </div>

        <input
          type="text"
          value={budgetLabel}
          onChange={(e) => setBudgetLabel(e.target.value)}
          placeholder="Label siklus (mis. Siklus Des 2026)"
          className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900"
          required
        />

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Tanggal Mulai</label>
            <input
              type="date"
              value={periodStart}
              onChange={(e) => setPeriodStart(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Tanggal Selesai</label>
            <input
              type="date"
              value={periodEnd}
              onChange={(e) => setPeriodEnd(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
              required
            />
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Total Limit (IDR)</label>
            <input
              type="number"
              min={0}
              value={totalLimit}
              onChange={(e) => setTotalLimit(e.target.value)}
              placeholder="3000000"
              className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Warning (%)</label>
            <input
              type="number"
              min={1}
              max={100}
              value={warnPct}
              onChange={(e) => setWarnPct(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] text-slate-500">Hard Alert (%)</label>
            <input
              type="number"
              min={1}
              max={100}
              value={hardPct}
              onChange={(e) => setHardPct(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
              required
            />
          </div>
        </div>

        {expenseCategories.length > 0 && (
          <div className="space-y-2 border-t border-slate-100 pt-2">
            <p className="text-[11px] font-medium text-slate-600">
              Alokasi per Kategori (opsional)
            </p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {expenseCategories.map((cat) => (
                <div key={cat.id} className="flex items-center gap-2">
                  <span className="w-24 truncate text-xs text-slate-700">{cat.name}</span>
                  <input
                    type="number"
                    min={0}
                    value={allocMap[cat.id] ?? ''}
                    onChange={(e) =>
                      setAllocMap((prev) => ({ ...prev, [cat.id]: e.target.value }))
                    }
                    placeholder="Limit IDR"
                    className="flex-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-900"
                  />
                </div>
              ))}
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          Simpan Siklus Budget
        </button>
      </form>

      {/* Master Akun & Kategori */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <form
          onSubmit={handleCreateAccount}
          className="rounded-xl border border-slate-200 bg-white p-4 space-y-3"
        >
          <h3 className="text-sm font-semibold text-slate-900">Akun ({accounts.length})</h3>
          <div className="flex flex-wrap gap-1.5">
            {accounts.map((a) => (
              <span
                key={a.id}
                className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700"
              >
                {a.name}
              </span>
            ))}
          </div>
          <input
            type="text"
            value={accName}
            onChange={(e) => setAccName(e.target.value)}
            placeholder="Nama akun (mis. BCA, GoPay)"
            className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
            required
          />
          <select
            value={accType}
            onChange={(e) => setAccType(e.target.value as Account['account_type'])}
            className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
          >
            <option value="bank">Bank</option>
            <option value="ewallet">E-Wallet</option>
            <option value="cash">Cash</option>
            <option value="credit_card">Kartu Kredit</option>
            <option value="other">Lainnya</option>
          </select>
          <input
            type="text"
            value={accAliases}
            onChange={(e) => setAccAliases(e.target.value)}
            placeholder="Aliases pisah koma (mis. mbca, m-bca)"
            className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
          />
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            Tambah Akun
          </button>
        </form>

        <form
          onSubmit={handleCreateCategory}
          className="rounded-xl border border-slate-200 bg-white p-4 space-y-3"
        >
          <h3 className="text-sm font-semibold text-slate-900">Kategori ({categories.length})</h3>
          <div className="flex flex-wrap gap-1.5">
            {categories.map((c) => (
              <span
                key={c.id}
                className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700"
              >
                {c.name}
              </span>
            ))}
          </div>
          <input
            type="text"
            value={catName}
            onChange={(e) => setCatName(e.target.value)}
            placeholder="Nama kategori (mis. Makan, Transport)"
            className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
            required
          />
          <select
            value={catKind}
            onChange={(e) => setCatKind(e.target.value as TxType)}
            className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
          >
            <option value="expense">Pengeluaran</option>
            <option value="income">Pemasukan</option>
            <option value="transfer">Transfer</option>
          </select>
          <input
            type="text"
            value={catAliases}
            onChange={(e) => setCatAliases(e.target.value)}
            placeholder="Aliases pisah koma (mis. kopi, ngopi, makan siang)"
            className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
          />
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            Tambah Kategori
          </button>
        </form>
      </div>

      {/* Kunci / Ganti Token */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 flex items-center justify-between">
        <div>
          <p className="text-sm font-semibold text-slate-900">Sesi API Token</p>
          <p className="text-xs text-slate-500">Kunci dashboard dan hapus token dari browser ini.</p>
        </div>
        <button
          type="button"
          onClick={onLogout}
          className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 px-3 py-2 text-xs font-medium text-red-600 hover:bg-red-50"
        >
          <LogOut className="h-3.5 w-3.5" />
          Kunci
        </button>
      </div>
    </div>
  )
}
