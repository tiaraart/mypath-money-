import { useState } from 'react'
import { Pencil, Search, Trash2, X } from 'lucide-react'
import { api, type Account, type Category, type Transaction } from '../api/client'
import { AddTransactionForm } from '../components/AddTransactionForm'
import { formatDateTime, formatIDR } from '../lib/format'

interface TransactionsPageProps {
  items: Transaction[]
  accounts: Account[]
  categories: Category[]
  onUpdated: () => void
}

export function TransactionsPage({
  items,
  accounts,
  categories,
  onUpdated,
}: TransactionsPageProps) {
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<Transaction | null>(null)
  const [editAmount, setEditAmount] = useState('')
  const [editCategory, setEditCategory] = useState('')
  const [editAccount, setEditAccount] = useState('')
  const [editMerchant, setEditMerchant] = useState('')
  const [editNote, setEditNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const filtered = items.filter((tx) => {
    if (!search.trim()) return true
    const q = search.toLowerCase()
    return (
      (tx.merchant?.toLowerCase().includes(q) ?? false) ||
      (tx.note?.toLowerCase().includes(q) ?? false) ||
      (tx.raw_text?.toLowerCase().includes(q) ?? false) ||
      (tx.category_name?.toLowerCase().includes(q) ?? false) ||
      (tx.account_name?.toLowerCase().includes(q) ?? false)
    )
  })

  function openEdit(tx: Transaction) {
    setEditing(tx)
    setEditAmount(String(tx.amount))
    setEditCategory(tx.category_id ?? '')
    setEditAccount(tx.account_id ?? '')
    setEditMerchant(tx.merchant ?? '')
    setEditNote(tx.note ?? '')
    setError(null)
  }

  async function saveEdit() {
    if (!editing) return
    const numAmount = Number(editAmount.replace(/[^\d]/g, ''))
    if (!numAmount || numAmount <= 0) {
      setError('Nominal tidak valid.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await api.patchTransaction(editing.id, {
        amount: numAmount,
        category_id: editCategory || null,
        account_id: editAccount || null,
        merchant: editMerchant.trim() || null,
        note: editNote.trim() || null,
      })
      setEditing(null)
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menyimpan koreksi.')
    } finally {
      setBusy(false)
    }
  }

  async function handleDelete(txId: string) {
    setBusy(true)
    setError(null)
    try {
      await api.deleteTransaction(txId)
      if (editing?.id === txId) setEditing(null)
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus transaksi.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <AddTransactionForm accounts={accounts} categories={categories} onCreated={onUpdated} />

      {/* Panel Koreksi Transaksi */}
      {editing && (
        <div className="rounded-xl border border-slate-900 bg-white p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Koreksi Transaksi</h3>
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="text-slate-400 hover:text-slate-900"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {editing.raw_text && (
            <p className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-500">
              Raw input asli: <span className="text-slate-700">{editing.raw_text}</span>
            </p>
          )}

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <input
              type="number"
              min={1}
              value={editAmount}
              onChange={(e) => setEditAmount(e.target.value)}
              className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
              placeholder="Nominal"
            />
            <select
              value={editCategory}
              onChange={(e) => setEditCategory(e.target.value)}
              className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
            >
              <option value="">-- Kategori --</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <select
              value={editAccount}
              onChange={(e) => setEditAccount(e.target.value)}
              className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
            >
              <option value="">-- Akun --</option>
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input
              type="text"
              value={editMerchant}
              onChange={(e) => setEditMerchant(e.target.value)}
              placeholder="Merchant"
              className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
            />
            <input
              type="text"
              value={editNote}
              onChange={(e) => setEditNote(e.target.value)}
              placeholder="Catatan"
              className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs text-slate-900"
            />
          </div>

          {error && <p className="text-xs text-red-600">{error}</p>}

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditing(null)}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-700"
            >
              Batal
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={saveEdit}
              className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {busy ? 'Menyimpan...' : 'Simpan Koreksi'}
            </button>
          </div>
        </div>
      )}

      {/* Daftar Riwayat Transaksi */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-sm font-semibold text-slate-900">
            Riwayat Transaksi ({filtered.length})
          </h2>
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Cari merchant, kategori, akun..."
              className="w-full rounded-lg border border-slate-200 py-1.5 pr-3 pl-8 text-xs text-slate-900 focus:border-slate-900 focus:outline-none sm:w-56"
            />
          </div>
        </div>

        {filtered.length === 0 ? (
          <p className="py-6 text-center text-xs text-slate-500">Belum ada transaksi.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {filtered.map((tx) => (
              <div key={tx.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <p className="truncate text-sm font-medium text-slate-900">
                      {tx.merchant || tx.note || tx.raw_text || tx.category_name || 'Transaksi'}
                    </p>
                    {tx.needs_review && (
                      <span className="shrink-0 rounded-full border border-red-200 bg-red-50 px-1.5 py-0.5 text-[10px] font-medium text-red-600">
                        Review
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    {tx.category_name ?? 'Tanpa kategori'} · {tx.account_name ?? 'Tanpa akun'} ·{' '}
                    {formatDateTime(tx.occurred_at)}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <span
                    className={`text-sm font-semibold ${
                      tx.tx_type === 'income' ? 'text-slate-900' : 'text-slate-900'
                    }`}
                  >
                    {tx.tx_type === 'income' ? '+' : '-'}
                    {formatIDR(tx.amount)}
                  </span>
                  <button
                    type="button"
                    onClick={() => openEdit(tx)}
                    title="Koreksi"
                    className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-900"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleDelete(tx.id)}
                    title="Hapus (soft-delete)"
                    className="rounded-md p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
