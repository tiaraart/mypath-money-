import type { ThresholdStatus } from '../api/client'

const idrFormatter = new Intl.NumberFormat('id-ID', {
  style: 'currency',
  currency: 'IDR',
  maximumFractionDigits: 0,
})

export function formatIDR(amount: number): string {
  return idrFormatter.format(amount)
}

export function formatShortDate(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) return isoDate
  return date.toLocaleDateString('id-ID', {
    day: 'numeric',
    month: 'short',
  })
}

export function formatDateTime(isoDate: string): string {
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) return isoDate
  return date.toLocaleString('id-ID', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function statusLabel(status: ThresholdStatus): string {
  switch (status) {
    case 'ok':
      return 'Aman'
    case 'warning':
      return 'Warning'
    case 'hard_alert':
      return 'Hard Alert'
    case 'overshoot':
      return 'Overshoot'
  }
}

export function isAlertStatus(status: ThresholdStatus): boolean {
  return status === 'hard_alert' || status === 'overshoot'
}
