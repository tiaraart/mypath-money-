export type TxType = 'expense' | 'income' | 'transfer'
export type ThresholdStatus = 'ok' | 'warning' | 'hard_alert' | 'overshoot'

export interface Account {
  id: string
  name: string
  account_type: 'cash' | 'bank' | 'ewallet' | 'credit_card' | 'other'
  currency: string
  initial_balance: number
  aliases: string[]
  is_active: boolean
}

export interface Category {
  id: string
  name: string
  kind: TxType
  color: string | null
  icon: string | null
  aliases: string[]
  is_active: boolean
}

export interface BudgetBucketStatus {
  limit: number
  spent: number
  remaining: number
  utilization_pct: number
  warning_threshold_pct: number
  hard_alert_threshold_pct: number
  status: ThresholdStatus
}

export interface CategoryBudgetSummary extends BudgetBucketStatus {
  category_id: string
  category_name: string
  color: string | null
  icon: string | null
}

export interface SummaryResponse {
  as_of: string
  timezone: string
  budget_id: string | null
  budget_label: string | null
  period_start: string | null
  period_end: string | null
  total_days: number
  elapsed_days: number
  remaining_days: number
  total_income: number
  total_expense: number
  unallocated_expense: number
  daily_burn_rate: number
  safe_daily_spend: number
  projected_spend: number
  needs_review_count: number
  overall: BudgetBucketStatus | null
  categories: CategoryBudgetSummary[]
}

export interface Transaction {
  id: string
  raw_input_id: string | null
  idempotency_key: string | null
  account_id: string | null
  account_name: string | null
  category_id: string | null
  category_name: string | null
  tx_type: TxType
  amount: number
  currency: string
  merchant: string | null
  note: string | null
  raw_text: string | null
  occurred_at: string
  needs_review: boolean
  review_reasons: string[]
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export interface TransactionListResponse {
  total: number
  limit: number
  offset: number
  items: Transaction[]
}

export interface BudgetImpactDetail {
  before_spent: number
  after_spent: number
  limit: number
  remaining_after: number
  utilization_pct_after: number
  warning_threshold_pct: number
  hard_alert_threshold_pct: number
  status_before: ThresholdStatus
  status_after: ThresholdStatus
  threshold_crossed: boolean
}

export interface BudgetImpactResponse {
  budget_id: string | null
  budget_label: string | null
  overall: BudgetImpactDetail | null
  category: BudgetImpactDetail | null
  category_name: string | null
  safe_daily_spend_after: number | null
  remaining_days: number | null
}

export interface ParsedPreview {
  amount: number | null
  tx_type: TxType
  account_id: string | null
  account_name: string | null
  category_id: string | null
  category_name: string | null
  merchant: string | null
  note: string | null
  needs_review: boolean
  review_reasons: string[]
  parse_status: 'parsed' | 'needs_review' | 'failed'
  parse_confidence: string
}

export interface TransactionIngestPayload {
  raw_text?: string
  source?: 'ios_shortcut' | 'web' | 'api'
  dry_run?: boolean
  occurred_at?: string
  amount?: number
  tx_type?: TxType
  account_id?: string
  category_id?: string
  merchant?: string
  note?: string
}

export interface TransactionIngestResponse {
  dry_run: boolean
  idempotent_replay: boolean
  transaction: Transaction | null
  parsed: ParsedPreview
  budget_impact: BudgetImpactResponse | null
}

export interface TransactionPatchPayload {
  account_id?: string | null
  category_id?: string | null
  tx_type?: TxType
  amount?: number
  merchant?: string | null
  note?: string | null
  occurred_at?: string
  needs_review?: boolean
}

export interface MonthlyBudgetCreatePayload {
  label: string
  period_start: string
  period_end: string
  total_limit: number
  warning_threshold_pct: number
  hard_alert_threshold_pct: number
  notes?: string
  allocations: Array<{
    category_id: string
    allocated_amount: number
    warning_threshold_pct?: number | null
    hard_alert_threshold_pct?: number | null
  }>
}

export class ApiError extends Error {
  status: number
  detail: unknown

  constructor(status: number, message: string, detail?: unknown) {
    super(message)
    this.status = status
    this.detail = detail
  }
}

const STORAGE_TOKEN_KEY = 'mypath_money_token'
const STORAGE_URL_KEY = 'mypath_money_api_url'

export function getStoredConfig(): { apiUrl: string; token: string } {
  const defaultUrl = (import.meta.env.VITE_API_URL as string | undefined) || 'http://localhost:8000'
  return {
    apiUrl: localStorage.getItem(STORAGE_URL_KEY) || defaultUrl,
    token: localStorage.getItem(STORAGE_TOKEN_KEY) || '',
  }
}

export function saveStoredConfig(apiUrl: string, token: string): void {
  localStorage.setItem(STORAGE_URL_KEY, apiUrl.replace(/\/+$/, ''))
  localStorage.setItem(STORAGE_TOKEN_KEY, token.trim())
}

export function clearStoredToken(): void {
  localStorage.removeItem(STORAGE_TOKEN_KEY)
}

function generateIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `web-${crypto.randomUUID()}`
  }
  return `web-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

async function request<T>(
  path: string,
  options: RequestInit & { apiUrlOverride?: string; tokenOverride?: string } = {},
): Promise<T> {
  const { apiUrl, token } = getStoredConfig()
  const baseUrl = (options.apiUrlOverride ?? apiUrl).replace(/\/+$/, '')
  const bearer = options.tokenOverride ?? token

  const headers = new Headers(options.headers)
  if (bearer) {
    headers.set('Authorization', `Bearer ${bearer}`)
  }
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const res = await fetch(`${baseUrl}${path}`, {
    ...options,
    headers,
  })

  if (!res.ok) {
    let detail: unknown = null
    let message = `HTTP ${res.status}`
    try {
      const json = (await res.json()) as { detail?: unknown }
      detail = json.detail
      if (typeof json.detail === 'string') {
        message = json.detail
      } else if (json.detail && typeof json.detail === 'object' && 'message' in json.detail) {
        message = String((json.detail as { message: unknown }).message)
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(res.status, message, detail)
  }

  return (await res.json()) as T
}

export const api = {
  verifyToken(apiUrl: string, token: string): Promise<SummaryResponse> {
    return request<SummaryResponse>('/v1/summary', {
      apiUrlOverride: apiUrl,
      tokenOverride: token,
    })
  },

  getSummary(params?: { as_of?: string; budget_id?: string }): Promise<SummaryResponse> {
    const qs = new URLSearchParams()
    if (params?.as_of) qs.set('as_of', params.as_of)
    if (params?.budget_id) qs.set('budget_id', params.budget_id)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<SummaryResponse>(`/v1/summary${suffix}`)
  },

  getTransactions(params?: {
    needs_review?: boolean
    search?: string
    category_id?: string
    account_id?: string
    limit?: number
    offset?: number
  }): Promise<TransactionListResponse> {
    const qs = new URLSearchParams()
    if (params?.needs_review !== undefined) qs.set('needs_review', String(params.needs_review))
    if (params?.search) qs.set('search', params.search)
    if (params?.category_id) qs.set('category_id', params.category_id)
    if (params?.account_id) qs.set('account_id', params.account_id)
    if (params?.limit) qs.set('limit', String(params.limit))
    if (params?.offset) qs.set('offset', String(params.offset))
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<TransactionListResponse>(`/v1/transactions${suffix}`)
  },

  createTransaction(
    payload: TransactionIngestPayload,
    idempotencyKey?: string,
  ): Promise<TransactionIngestResponse> {
    const headers: Record<string, string> = {}
    if (!payload.dry_run) {
      headers['Idempotency-Key'] = idempotencyKey || generateIdempotencyKey()
    }
    return request<TransactionIngestResponse>('/v1/transactions', {
      method: 'POST',
      headers,
      body: JSON.stringify({ source: 'web', ...payload }),
    })
  },

  patchTransaction(id: string, payload: TransactionPatchPayload): Promise<Transaction> {
    return request<Transaction>(`/v1/transactions/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },

  deleteTransaction(id: string): Promise<{ id: string; deleted_at: string; soft_deleted: boolean }> {
    return request(`/v1/transactions/${id}`, { method: 'DELETE' })
  },

  getAccounts(): Promise<Account[]> {
    return request<Account[]>('/v1/accounts')
  },

  createAccount(payload: {
    name: string
    account_type: Account['account_type']
    aliases: string[]
  }): Promise<Account> {
    return request<Account>('/v1/accounts', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  getCategories(): Promise<Category[]> {
    return request<Category[]>('/v1/categories')
  },

  createCategory(payload: {
    name: string
    kind: TxType
    aliases: string[]
  }): Promise<Category> {
    return request<Category>('/v1/categories', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  createBudget(payload: MonthlyBudgetCreatePayload): Promise<unknown> {
    return request('/v1/budgets', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
}
