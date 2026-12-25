-- 001_init_schema.sql
-- myPath Money — PostgreSQL 15+ (Kompatibel Supabase & Neon)
-- Sinkron dengan Alembic revision 20261224_0001.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. ACCOUNTS
CREATE TABLE accounts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL UNIQUE,
    account_type    TEXT NOT NULL DEFAULT 'bank'
                    CHECK (account_type IN ('cash', 'bank', 'ewallet', 'credit_card', 'other')),
    currency        CHAR(3) NOT NULL DEFAULT 'IDR',
    initial_balance BIGINT NOT NULL DEFAULT 0,
    aliases         TEXT[] NOT NULL DEFAULT '{}',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_accounts_updated_at
    BEFORE UPDATE ON accounts
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- 2. CATEGORIES
CREATE TABLE categories (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL UNIQUE,
    kind            TEXT NOT NULL DEFAULT 'expense'
                    CHECK (kind IN ('expense', 'income', 'transfer')),
    color           TEXT,
    icon            TEXT,
    aliases         TEXT[] NOT NULL DEFAULT '{}',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_categories_updated_at
    BEFORE UPDATE ON categories
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- 3. MONTHLY BUDGETS (Mendukung siklus tanggal custom & threshold custom)
CREATE TABLE monthly_budgets (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    label                    TEXT NOT NULL UNIQUE,
    period_start             DATE NOT NULL,
    period_end               DATE NOT NULL,
    total_limit              BIGINT NOT NULL CHECK (total_limit >= 0),
    warning_threshold_pct    SMALLINT NOT NULL DEFAULT 75 CHECK (warning_threshold_pct BETWEEN 1 AND 100),
    hard_alert_threshold_pct SMALLINT NOT NULL DEFAULT 90 CHECK (hard_alert_threshold_pct BETWEEN 1 AND 100),
    notes                    TEXT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_monthly_budgets_period UNIQUE (period_start, period_end),
    CONSTRAINT chk_monthly_budgets_period_order CHECK (period_start <= period_end),
    CONSTRAINT chk_monthly_budgets_threshold_order CHECK (warning_threshold_pct <= hard_alert_threshold_pct)
);

CREATE INDEX idx_monthly_budgets_period ON monthly_budgets (period_start, period_end);

CREATE TRIGGER trg_monthly_budgets_updated_at
    BEFORE UPDATE ON monthly_budgets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- 4. BUDGET ALLOCATIONS (Per kategori per siklus + optional override threshold)
CREATE TABLE budget_allocations (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    monthly_budget_id        UUID NOT NULL REFERENCES monthly_budgets(id) ON DELETE CASCADE,
    category_id              UUID NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    allocated_amount         BIGINT NOT NULL CHECK (allocated_amount >= 0),
    warning_threshold_pct    SMALLINT CHECK (warning_threshold_pct IS NULL OR warning_threshold_pct BETWEEN 1 AND 100),
    hard_alert_threshold_pct SMALLINT CHECK (hard_alert_threshold_pct IS NULL OR hard_alert_threshold_pct BETWEEN 1 AND 100),
    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_budget_allocation_cycle_cat UNIQUE (monthly_budget_id, category_id),
    CONSTRAINT chk_budget_allocations_threshold_order CHECK (
        warning_threshold_pct IS NULL
        OR hard_alert_threshold_pct IS NULL
        OR warning_threshold_pct <= hard_alert_threshold_pct
    )
);

CREATE INDEX idx_budget_allocations_budget_id ON budget_allocations (monthly_budget_id);

CREATE TRIGGER trg_budget_allocations_updated_at
    BEFORE UPDATE ON budget_allocations
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- 5. RAW INPUTS (Audit Trail Mentah & Idempotency Guard)
CREATE TABLE raw_inputs (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key  TEXT NOT NULL UNIQUE,
    source           TEXT NOT NULL DEFAULT 'ios_shortcut'
                     CHECK (source IN ('ios_shortcut', 'web', 'api')),
    raw_text         TEXT,
    raw_payload      JSONB NOT NULL DEFAULT '{}'::jsonb,
    parse_status     TEXT NOT NULL CHECK (parse_status IN ('parsed', 'needs_review', 'failed')),
    parse_confidence NUMERIC(3, 2) CHECK (parse_confidence IS NULL OR (parse_confidence >= 0 AND parse_confidence <= 1)),
    parse_notes      TEXT,
    received_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_raw_inputs_received_at ON raw_inputs (received_at DESC);

-- 6. TRANSACTIONS (Entitas Finansial Terstruktur, Soft-Delete)
CREATE TABLE transactions (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    raw_input_id     UUID REFERENCES raw_inputs(id) ON DELETE SET NULL,
    idempotency_key  TEXT,
    account_id       UUID REFERENCES accounts(id) ON DELETE RESTRICT,
    category_id      UUID REFERENCES categories(id) ON DELETE RESTRICT,
    tx_type          TEXT NOT NULL DEFAULT 'expense'
                     CHECK (tx_type IN ('expense', 'income', 'transfer')),
    amount           BIGINT NOT NULL CHECK (amount > 0),
    currency         CHAR(3) NOT NULL DEFAULT 'IDR',
    merchant         TEXT,
    note             TEXT,
    occurred_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    needs_review     BOOLEAN NOT NULL DEFAULT FALSE,
    review_reasons   TEXT[] NOT NULL DEFAULT '{}',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at       TIMESTAMPTZ NULL
);

CREATE UNIQUE INDEX uq_transactions_idempotency_key
    ON transactions (idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE INDEX idx_transactions_active_occurred
    ON transactions (occurred_at DESC)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_transactions_needs_review_inbox
    ON transactions (occurred_at DESC)
    WHERE deleted_at IS NULL AND needs_review = TRUE;

CREATE INDEX idx_transactions_category_occurred
    ON transactions (category_id, occurred_at)
    WHERE deleted_at IS NULL;

CREATE INDEX idx_transactions_account_occurred
    ON transactions (account_id, occurred_at)
    WHERE deleted_at IS NULL;

CREATE TRIGGER trg_transactions_updated_at
    BEFORE UPDATE ON transactions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
