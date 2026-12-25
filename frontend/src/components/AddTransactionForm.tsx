import { useState, type FormEvent } from 'react'
import {
  api,
  type Account,
  type Category,
  type TransactionIngestResponse,
  type TxType,
} from '../api/client'
import { formatIDR, isAlertStatus, statusLabel } from '../lib/format'

interface AddTransactionFormProps {
  accounts: Account[]
  categories: Category[]
  onCreated: () => void
}

export function AddTransactionForm({
  accounts,
  categories,
  onCreated,
}: AddTransactionFormProps) {
  const [mode, setMode] = useState<'quick' | 'manual'>('quick')

  // Quick Text state
  const [rawText, setRawText] = useState('')
  const [simResult, setSimResult] = useState<TransactionIngestResponse | null>(null)

  // Manual state
  const [txType, setTxType] = useState<TxType>('expense')
  const [amount, setAmount] = useState('')
  const [accountId, setAccountId] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [merchant, setMerchant] = useState('')
  const [note, setNote] = useState('')

  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  async function handleQuickAction(dryRun: boolean) {
    if (!rawText.trim()) {
      setError('Ketik teks transaksi terlebih dahulu, mis. "kopi 25k gopay".')
      return
    }
    setSubmitting(true)
    setError(null)
    setSuccessMsg(null)
    try {
      const res = await api.createTransaction({
        raw_text: rawText.trim(),
        dry_run: dryRun,
        source: 'web',
      })
      if (dryRun) {
        setSimResult(res)
      } else {
        setSimResult(null)
        setRawText('')
        setSuccessMsg(
          res.parsed.needs_review
            ? 'Tersimpan ke Needs Review Inbox untuk dilengkapi.'
            : 'Transaksi berhasil disimpan.',
        )
        onCreated()
      }
    } catch (err) {
      setSimResult(null)
      setError(err instanceof Error ? err.message : 'Gagal memproses transaksi.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleManualSubmit(e: FormEvent) {
    e.preventDefault()
    const numAmount = Number(amount.replace(/[^\d]/g, ''))
    if (!numAmount || numAmount <= 0) {
      setError('Nominal harus lebih besar dari 0.')
      return
    }
    setSubmitting(true)
    setError(null)
    setSuccessMsg(null)
    try {
      await api.createTransaction({
        source: 'web',
        tx_type: txType,
        amount: numAmount,
        account_id: accountId || undefined,
        category_id: categoryId || undefined,
        merchant: merchant.trim() || undefined,
        note: note.trim() || undefined,
      })
      setAmount('')
      setMerchant('')
      setNote('')
      setSuccessMsg('Transaksi berhasil disimpan.')
      onCreated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan transaksi.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-4 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-slate-900">Catat Transaksi</h2>
        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
          <button
            type="button"
            onClick={() => {
              setMode('quick')
              setError(null)
              setSuccessMsg(null)
            }}
            className={`rounded-md px-2.5 py-1 font-medium ${
              mode === 'quick' ? 'bg-slate-900 text-white' : 'text-slate-600'
            }`}
          >
            Quick Text
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('manual')
              setError(null)
              setSuccessMsg(null)
              setSimResult(null)
            }}
            className={`rounded-md px-2.5 py-1 font-medium ${
              mode === 'manual' ? 'bg-slate-900 text-white' : 'text-slate-600'
            }`}
          >
            Form Manual
          </button>
        </div>
      </div>

      {mode === 'quick' ? (
        <div className="space-y-3">
          <input
            type="text"
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder='Contoh: "makan siang 35k gopay" atau "kopi 25rb bca"'
            className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          />

          <div className="flex gap-2">
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleQuickAction(true)}
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-900 hover:bg-slate-50 disabled:opacity-50"
            >
              Simulasi (Dry-Run)
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleQuickAction(false)}
              className="flex-1 rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {submitting ? 'Memproses...' : 'Simpan Transaksi'}
            </button>
          </div>

          {simResult && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-2">
              <div className="flex items-center justify-between font-medium text-slate-900">
                <span>Preview Simulasi (Belum Disimpan)</span>
                <span>{simResult.parsed.amount ? formatIDR(simResult.parsed.amount) : '-'}</span>
              </div>
              <div className="grid grid-cols-2 gap-1 text-slate-600">
                <div>Kategori: {simResult.parsed.category_name ?? 'Belum dikenali'}</div>
                <div>Akun: {simResult.parsed.account_name ?? 'Belum dikenali'}</div>
                <div>Merchant: {simResult.parsed.merchant ?? '-'}</div>
                <div>
                  Status:{' '}
                  {simResult.parsed.needs_review ? (
                    <span className="font-medium text-red-600">Needs Review</span>
                  ) : (
                    'Lengkap'
                  )}
                </div>
              </div>

              {simResult.budget_impact?.overall && (
                <div className="border-t border-slate-200 pt-2 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-600">Dampak Budget Total:</span>
                    <span
                      className={
                        isAlertStatus(simResult.budget_impact.overall.status_after)
                          ? 'font-semibold text-red-600'
                          : 'font-medium text-slate-900'
                      }
                    >
                      {formatIDR(simResult.budget_impact.overall.after_spent)} /{' '}
                      {formatIDR(simResult.budget_impact.overall.limit)} (
                      {statusLabel(simResult.budget_impact.overall.status_after)})
                    </span>
                  </div>
                  {simResult.budget_impact.category && (
                    <div className="flex items-center justify-between">
                      <span className="text-slate-600">
                        Pos {simResult.budget_impact.category_name}:
                      </span>
                      <span
                        className={
                          isAlertStatus(simResult.budget_impact.category.status_after)
                            ? 'font-semibold text-red-600'
                            : 'font-medium text-slate-900'
                        }
                      >
                        {simResult.budget_impact.category.utilization_pct_after.toFixed(1)}% (
                        {statusLabel(simResult.budget_impact.category.status_after)})
                      </span>
                    </div>
                  )}
                  {simResult.budget_impact.safe_daily_spend_after !== null && (
                    <div className="flex items-center justify-between text-slate-600">
                      <span>Safe Daily Spend Setelahnya:</span>
                      <span className="font-medium text-slate-900">
                        {formatIDR(simResult.budget_impact.safe_daily_spend_after)}/hari
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <form onSubmit={handleManualSubmit} className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-xs text-slate-600">Tipe</label>
              <select
                value={txType}
                onChange={(e) => setTxType(e.target.value as TxType)}
                className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-sm text-slate-900"
              >
                <option value="expense">Pengeluaran</option>
                <option value="income">Pemasukan</option>
                <option value="transfer">Transfer</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-600">Nominal (IDR)</label>
              <input
                type="number"
                min={1}
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="35000"
                className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-sm text-slate-900"
                required
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-xs text-slate-600">Kategori</label>
              <select
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-sm text-slate-900"
              >
                <option value="">-- Pilih --</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-600">Akun</label>
              <select
                value={accountId}
                onChange={(e) => setAccountId(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-2.5 py-2 text-sm text-slate-900"
              >
                <option value="">-- Pilih --</option>
                {accounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              value={merchant}
              onChange={(e) => setMerchant(e.target.value)}
              placeholder="Merchant (opsional)"
              className="rounded-lg border border-slate-200 px-2.5 py-2 text-sm text-slate-900"
            />
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Catatan (opsional)"
              className="rounded-lg border border-slate-200 px-2.5 py-2 text-sm text-slate-900"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {submitting ? 'Menyimpan...' : 'Simpan Transaksi'}
          </button>
        </form>
      )}

      {error && (
        <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900">
          {successMsg}
        </div>
      )}
    </div>
  )
}
