import { useState, type FormEvent } from 'react'
import { Lock } from 'lucide-react'
import { api, getStoredConfig, saveStoredConfig } from '../api/client'

interface UnlockScreenProps {
  onUnlocked: () => void
}

export function UnlockScreen({ onUnlocked }: UnlockScreenProps) {
  const initial = getStoredConfig()
  const [apiUrl, setApiUrl] = useState(initial.apiUrl)
  const [token, setToken] = useState(initial.token)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!token.trim()) {
      setError('Token wajib diisi.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      await api.verifyToken(apiUrl.trim(), token.trim())
      saveStoredConfig(apiUrl.trim(), token.trim())
      onUnlocked()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal terhubung ke API.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-sm rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-900 text-white">
            <Lock className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-900">myPath Money</h1>
            <p className="text-xs text-slate-500">Masukkan INGEST_TOKEN untuk membuka dashboard</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">API Base URL</label>
            <input
              type="url"
              value={apiUrl}
              onChange={(e) => setApiUrl(e.target.value)}
              placeholder="http://localhost:8000"
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              required
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Bearer Token</label>
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="INGEST_TOKEN"
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              required
            />
          </div>

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {loading ? 'Memverifikasi...' : 'Buka Dashboard'}
          </button>
        </form>
      </div>
    </div>
  )
}
