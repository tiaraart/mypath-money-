import type { ThresholdStatus } from '../api/client'
import { isAlertStatus, statusLabel } from '../lib/format'

interface ProgressBarProps {
  utilizationPct: number
  warningPct: number
  hardAlertPct: number
  status: ThresholdStatus
}

/**
 * Progress bar 2-warna (Slate #0F172A untuk normal/warning, Red #DC2626 untuk hard_alert/overshoot).
 */
export function ProgressBar({
  utilizationPct,
  warningPct,
  hardAlertPct,
  status,
}: ProgressBarProps) {
  const clampedWidth = Math.min(100, Math.max(0, utilizationPct))
  const isAlert = isAlertStatus(status)

  return (
    <div className="space-y-1.5">
      <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className={`h-full rounded-full transition-all ${isAlert ? 'bg-red-600' : 'bg-slate-900'}`}
          style={{ width: `${clampedWidth}%` }}
        />
        {/* Penanda garis threshold warning & hard_alert */}
        <div
          className="absolute top-0 bottom-0 w-px bg-slate-400/70"
          style={{ left: `${Math.min(100, warningPct)}%` }}
          title={`Warning ${warningPct}%`}
        />
        <div
          className="absolute top-0 bottom-0 w-px bg-red-600/70"
          style={{ left: `${Math.min(100, hardAlertPct)}%` }}
          title={`Hard Alert ${hardAlertPct}%`}
        />
      </div>

      <div className="flex items-center justify-between text-xs">
        <span className={isAlert ? 'font-medium text-red-600' : 'text-slate-500'}>
          {utilizationPct.toFixed(1)}% terpakai
        </span>
        <div className="flex items-center gap-2">
          <span className="text-[11px] text-slate-400">
            W:{warningPct}% · H:{hardAlertPct}%
          </span>
          <span
            className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
              isAlert
                ? 'bg-red-50 text-red-600 border border-red-200'
                : status === 'warning'
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-700'
            }`}
          >
            {statusLabel(status)}
          </span>
        </div>
      </div>
    </div>
  )
}
