import { AlertCircle, ArrowRight } from 'lucide-react'
import type { SummaryResponse } from '../api/client'
import { ProgressBar } from '../components/ProgressBar'
import { formatIDR, formatShortDate, isAlertStatus } from '../lib/format'

interface SummaryPageProps {
  summary: SummaryResponse | null
  onOpenInbox: () => void
  onOpenSettings: () => void
}

export function SummaryPage({ summary, onOpenInbox, onOpenSettings }: SummaryPageProps) {
  if (!summary) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
        Memuat ringkasan...
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {/* Banner Needs Review Inbox */}
      {summary.needs_review_count > 0 && (
        <button
          type="button"
          onClick={onOpenInbox}
          className="flex w-full items-center justify-between rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-left transition hover:bg-red-100/70"
        >
          <div className="flex items-center gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
            <div>
              <p className="text-xs font-semibold text-red-600">
                {summary.needs_review_count} transaksi perlu ditinjau
              </p>
              <p className="text-[11px] text-slate-600">
                Lengkapi kategori atau akun di Needs Review Inbox
              </p>
            </div>
          </div>
          <ArrowRight className="h-4 w-4 text-red-600" />
        </button>
      )}

      {!summary.overall ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-center space-y-3">
          <p className="text-sm font-medium text-slate-900">Belum ada siklus budget aktif</p>
          <p className="text-xs text-slate-500">
            Buat siklus budget (tanggal mulai–akhir & threshold custom) di tab Pengaturan.
          </p>
          <button
            type="button"
            onClick={onOpenSettings}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800"
          >
            Buka Pengaturan
          </button>
        </div>
      ) : (
        <>
          {/* Header Siklus & Total Budget */}
          <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs font-medium text-slate-500">
                  {summary.budget_label}
                </p>
                <p className="text-[11px] text-slate-400">
                  {summary.period_start && summary.period_end
                    ? `${formatShortDate(summary.period_start)} – ${formatShortDate(summary.period_end)} · Sisa ${summary.remaining_days} hari`
                    : ''}
                </p>
              </div>
              <div className="text-right">
                <p className="text-[11px] text-slate-500">Pemasukan</p>
                <p className="text-xs font-semibold text-slate-900">
                  {formatIDR(summary.total_income)}
                </p>
              </div>
            </div>

            <div className="flex items-baseline justify-between gap-2">
              <div>
                <p className="text-[11px] text-slate-500">Total Terpakai</p>
                <p
                  className={`text-2xl font-bold tracking-tight ${
                    isAlertStatus(summary.overall.status) ? 'text-red-600' : 'text-slate-900'
                  }`}
                >
                  {formatIDR(summary.overall.spent)}
                </p>
              </div>
              <div className="text-right">
                <p className="text-[11px] text-slate-500">Dari Limit</p>
                <p className="text-sm font-semibold text-slate-900">
                  {formatIDR(summary.overall.limit)}
                </p>
              </div>
            </div>

            <ProgressBar
              utilizationPct={summary.overall.utilization_pct}
              warningPct={summary.overall.warning_threshold_pct}
              hardAlertPct={summary.overall.hard_alert_threshold_pct}
              status={summary.overall.status}
            />
          </div>

          {/* Kartu Metrik Burn Rate & Safe Daily Spend */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-3.5">
              <p className="text-[11px] text-slate-500">Safe Daily Spend</p>
              <p className="mt-1 text-base font-bold text-slate-900">
                {formatIDR(summary.safe_daily_spend)}
              </p>
              <p className="text-[11px] text-slate-400">per hari ({summary.remaining_days} hr)</p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-3.5">
              <p className="text-[11px] text-slate-500">Sisa Budget</p>
              <p
                className={`mt-1 text-base font-bold ${
                  summary.overall.remaining < 0 ? 'text-red-600' : 'text-slate-900'
                }`}
              >
                {formatIDR(summary.overall.remaining)}
              </p>
              <p className="text-[11px] text-slate-400">hari ke-{summary.elapsed_days}/{summary.total_days}</p>
            </div>

            <div className="col-span-2 sm:col-span-1 rounded-xl border border-slate-200 bg-white p-3.5">
              <p className="text-[11px] text-slate-500">Burn Rate / Proyeksi</p>
              <p className="mt-1 text-base font-bold text-slate-900">
                {formatIDR(summary.daily_burn_rate)}
                <span className="text-xs font-normal text-slate-400">/hr</span>
              </p>
              <p
                className={`text-[11px] ${
                  summary.projected_spend > summary.overall.limit
                    ? 'font-medium text-red-600'
                    : 'text-slate-400'
                }`}
              >
                Proyeksi: {formatIDR(summary.projected_spend)}
              </p>
            </div>
          </div>

          {/* Progress Bar per Pos Kategori */}
          <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">Alokasi per Pos</h2>
              {summary.unallocated_expense > 0 && (
                <span className="text-xs text-slate-500">
                  Di luar pos: <strong className="text-slate-900">{formatIDR(summary.unallocated_expense)}</strong>
                </span>
              )}
            </div>

            {summary.categories.length === 0 ? (
              <p className="text-xs text-slate-500">
                Belum ada alokasi per kategori untuk siklus ini.
              </p>
            ) : (
              <div className="space-y-4">
                {summary.categories.map((cat) => (
                  <div key={cat.category_id} className="space-y-1.5">
                    <div className="flex items-baseline justify-between text-xs">
                      <span className="font-semibold text-slate-900">{cat.category_name}</span>
                      <span className="text-slate-600">
                        <strong
                          className={
                            isAlertStatus(cat.status) ? 'text-red-600' : 'text-slate-900'
                          }
                        >
                          {formatIDR(cat.spent)}
                        </strong>{' '}
                        / {formatIDR(cat.limit)}
                      </span>
                    </div>
                    <ProgressBar
                      utilizationPct={cat.utilization_pct}
                      warningPct={cat.warning_threshold_pct}
                      hardAlertPct={cat.hard_alert_threshold_pct}
                      status={cat.status}
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}
