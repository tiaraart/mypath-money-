import { useState } from 'react'
import { Check, Trash2 } from 'lucide-react'
import { api, type Account, type Category, type Transaction } from '../api/client'
import { formatDateTime, formatIDR } from '../lib/format'

interface InboxPageProps {
  items: Transaction[]
  accounts: Account[]
  categories: Category[]
  onUpdated: () => void
}

interface DraftState {
  category_id: string
  account_id: string
  merchant: string
}

export function InboxPage({ items, accounts, categories, onUpdated }: InboxPageProps) {
  const [drafts, setDrafts] = useState<Record<string, DraftState>>({})
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  function getDraft(tx: Transaction): DraftState {
    return (
      drafts[tx.id] ?? {
        category_id: tx.category_id ?? '',
        account_id: tx.account_id ?? '',
        merchant: tx.merchant ?? '',
      }
    )
  }

  function updateDraft(tx: Transaction, patch: Partial<DraftState>) {
    const current = getDraft(tx)
    setDrafts((prev) => ({
      ...prev,
      [tx.id]: { ...current, ...patch },
    }))
  }

  async function handleSave(tx: Transaction) {
    const draft = getDraft(tx)
    setBusyId(tx.id)
    setError(null)
    try {
      await api.patchTransaction(tx.id, {
        category_id: draft.category_id || null,
        account_id: draft.account_id || null,
        merchant: draft.merchant.trim() || null,
        needs_review: false,
      })
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memperbarui transaksi.')
    } finally {
      setBusyId(null)
    }
  }

  async function handleDelete(txId: string) {
    setBusyId(txId)
    setError(null)
    try {
      await api.deleteTransaction(txId)
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus transaksi.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Needs Review Inbox</h2>
          <p className="text-xs text-slate-500">
            Lengkapi kategori & akun untuk transaksi teks bebas yang belum lengkap.
          </p>
        </div>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-900">
          {items.length}
        </span>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
          {error}
        </div>
      )}

      {items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
          <p className="text-sm font-medium text-slate-900">Inbox bersih</p>
          <p className="mt-1 text-xs text-slate-500">
            Semua transaksi sudah memiliki kategori dan akun yang jelas.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((tx) => {
            const draft = getDraft(tx)
            const isBusy = busyId === tx.id
            return (
              <div
                key={tx.id}
                className="rounded-xl border border-slate-200 bg-white p-4 space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {tx.raw_text || tx.note || tx.merchant || '(Tanpa teks)'}
                    </p>
                    <p className="text-[11px] text-slate-400">{formatDateTime(tx.occurred_at)}</p>
                  </div>
                  <p className="text-sm font-bold text-slate-900">{formatIDR(tx.amount)}</p>
                </div>

                {tx.review_reasons.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {tx.review_reasons.map((reason) => (
                      <span
                        key={reason}
                        className="rounded-md border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-600"
                      >
                        {reason}
                      </span>
                    ))}
                  </div>
                )}

                {/* Inline Edit Kategori, Akun, Merchant */}
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  <select
                    value={draft.category_id}
                    onChange={(e) => updateDraft(tx, { category_id: e.target.value })}
                    className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  >
                    <option value="">-- Pilih Kategori --</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>

                  <select
                    value={draft.account_id}
                    onChange={(e) => updateDraft(tx, { account_id: e.target.value })}
                    className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  >
                    <option value="">-- Pilih Akun --</option>
                    {accounts.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name}
                      </option>
                    ))}
                  </select>

                  <input
                    type="text"
                    value={draft.merchant}
                    onChange={(e) => updateDraft(tx, { merchant: e.target.value })}
                    placeholder="Merchant / catatan singkat"
                    className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
                  />
                </div>

                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleDelete(tx.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Hapus
                  </button>
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleSave(tx)}
                    className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                  >
                    <Check className="h-3.5 w-3.5" />
                    {isBusy ? 'Menyimpan...' : 'Simpan & Selesai'}
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
