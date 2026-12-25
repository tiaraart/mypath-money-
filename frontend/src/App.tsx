import { useCallback, useEffect, useState } from 'react'
import { Inbox, LayoutDashboard, ListOrdered, RefreshCw, Settings } from 'lucide-react'
import {
  api,
  ApiError,
  clearStoredToken,
  getStoredConfig,
  type Account,
  type Category,
  type SummaryResponse,
  type Transaction,
} from './api/client'
import { UnlockScreen } from './components/UnlockScreen'
import { InboxPage } from './pages/InboxPage'
import { SettingsPage } from './pages/SettingsPage'
import { SummaryPage } from './pages/SummaryPage'
import { TransactionsPage } from './pages/TransactionsPage'

type TabId = 'summary' | 'inbox' | 'transactions' | 'settings'

export default function App() {
  const [unlocked, setUnlocked] = useState<boolean>(() => Boolean(getStoredConfig().token))
  const [activeTab, setActiveTab] = useState<TabId>('summary')

  const [summary, setSummary] = useState<SummaryResponse | null>(null)
  const [inboxItems, setInboxItems] = useState<Transaction[]>([])
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [accounts, setAccounts] = useState<Account[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const refreshAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [sum, inbox, txList, accs, cats] = await Promise.all([
        api.getSummary(),
        api.getTransactions({ needs_review: true, limit: 100 }),
        api.getTransactions({ limit: 100 }),
        api.getAccounts(),
        api.getCategories(),
      ])
      setSummary(sum)
      setInboxItems(inbox.items)
      setTransactions(txList.items)
      setAccounts(accs)
      setCategories(cats)
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredToken()
        setUnlocked(false)
        return
      }
      setError(err instanceof Error ? err.message : 'Gagal memuat data dari server.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (unlocked) {
      void refreshAll()
    }
  }, [unlocked, refreshAll])

  if (!unlocked) {
    return <UnlockScreen onUnlocked={() => setUnlocked(true)} />
  }

  const tabs: Array<{ id: TabId; label: string; icon: typeof LayoutDashboard; badge?: number }> = [
    { id: 'summary', label: 'Ringkasan', icon: LayoutDashboard },
    { id: 'inbox', label: 'Inbox', icon: Inbox, badge: inboxItems.length },
    { id: 'transactions', label: 'Transaksi', icon: ListOrdered },
    { id: 'settings', label: 'Pengaturan', icon: Settings },
  ]

  return (
    <div className="min-h-screen bg-slate-50 pb-20 sm:pb-8">
      {/* Top Header + Desktop Navigation */}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-6">
            <span className="text-sm font-bold tracking-tight text-slate-900">myPath Money</span>
            <nav className="hidden items-center gap-1 sm:flex">
              {tabs.map((tab) => {
                const Icon = tab.icon
                const active = activeTab === tab.id
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      active
                        ? 'bg-slate-900 text-white'
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {tab.label}
                    {tab.badge !== undefined && tab.badge > 0 && (
                      <span
                        className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                          active ? 'bg-red-600 text-white' : 'bg-red-600 text-white'
                        }`}
                      >
                        {tab.badge}
                      </span>
                    )}
                  </button>
                )
              })}
            </nav>
          </div>

          <button
            type="button"
            onClick={() => void refreshAll()}
            disabled={loading}
            title="Muat ulang data"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-3xl px-4 py-4">
        {error && (
          <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-600">
            {error}
          </div>
        )}

        {activeTab === 'summary' && (
          <SummaryPage
            summary={summary}
            onOpenInbox={() => setActiveTab('inbox')}
            onOpenSettings={() => setActiveTab('settings')}
          />
        )}
        {activeTab === 'inbox' && (
          <InboxPage
            items={inboxItems}
            accounts={accounts}
            categories={categories}
            onUpdated={() => void refreshAll()}
          />
        )}
        {activeTab === 'transactions' && (
          <TransactionsPage
            items={transactions}
            accounts={accounts}
            categories={categories}
            onUpdated={() => void refreshAll()}
          />
        )}
        {activeTab === 'settings' && (
          <SettingsPage
            accounts={accounts}
            categories={categories}
            onUpdated={() => void refreshAll()}
            onLogout={() => {
              clearStoredToken()
              setUnlocked(false)
            }}
          />
        )}
      </main>

      {/* Mobile Bottom Navigation (PWA iPhone friendly) */}
      <nav className="fixed right-0 bottom-0 left-0 z-20 border-t border-slate-200 bg-white sm:hidden">
        <div className="grid grid-cols-4">
          {tabs.map((tab) => {
            const Icon = tab.icon
            const active = activeTab === tab.id
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`relative flex flex-col items-center justify-center gap-1 py-2.5 text-[11px] font-medium ${
                  active ? 'text-slate-900' : 'text-slate-400'
                }`}
              >
                <div className="relative">
                  <Icon className="h-5 w-5" />
                  {tab.badge !== undefined && tab.badge > 0 && (
                    <span className="absolute -top-1.5 -right-2.5 rounded-full bg-red-600 px-1.5 py-0.2 text-[9px] font-bold text-white">
                      {tab.badge}
                    </span>
                  )}
                </div>
                <span>{tab.label}</span>
              </button>
            )
          })}
        </div>
      </nav>
    </div>
  )
}
