PRAGMA foreign_keys = ON;

-- ==========================================
-- DIMENSION TABLES
-- ==========================================

CREATE TABLE IF NOT EXISTS dim_date (
    date_key    INTEGER PRIMARY KEY,         -- YYYYMMDD
    full_date   TEXT NOT NULL UNIQUE,        -- YYYY-MM-DD
    year        INTEGER NOT NULL,
    quarter     INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month       INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name  TEXT NOT NULL,
    day_of_week TEXT NOT NULL,
    is_weekend  INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE IF NOT EXISTS dim_customers (
    customer_id    INTEGER PRIMARY KEY,
    age_band       TEXT NOT NULL,
    city_tier      TEXT NOT NULL CHECK (city_tier IN ('Tier 1', 'Tier 2', 'Tier 3')),
    income_segment TEXT NOT NULL CHECK (income_segment IN ('Mass', 'Affluent', 'HNI')),
    credit_limit   REAL NOT NULL CHECK (credit_limit > 0),
    card_tier      TEXT NOT NULL CHECK (card_tier IN ('Classic', 'Gold', 'Platinum', 'Signature')),
    signup_date    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_merchants (
    merchant_id   INTEGER PRIMARY KEY,
    merchant_name TEXT NOT NULL,
    mcc_category  TEXT NOT NULL,
    country       TEXT NOT NULL,
    risk_tier     TEXT NOT NULL CHECK (risk_tier IN ('Low', 'Medium', 'High'))
);

-- ==========================================
-- FACT TABLES
-- ==========================================

CREATE TABLE IF NOT EXISTS fact_transactions (
    txn_id        INTEGER PRIMARY KEY,
    date_key      INTEGER NOT NULL,
    txn_timestamp TEXT NOT NULL,             -- YYYY-MM-DD HH:MM:SS
    customer_id   INTEGER NOT NULL,
    merchant_id   INTEGER NOT NULL,
    amount        REAL NOT NULL CHECK (amount > 0),
    channel       TEXT NOT NULL CHECK (channel IN ('POS', 'Online CNP', 'Contactless', 'International')),
    is_fraud      INTEGER NOT NULL CHECK (is_fraud IN (0, 1)),
    declined_flag INTEGER NOT NULL CHECK (declined_flag IN (0, 1)),
    FOREIGN KEY (date_key)    REFERENCES dim_date(date_key),
    FOREIGN KEY (customer_id) REFERENCES dim_customers(customer_id),
    FOREIGN KEY (merchant_id) REFERENCES dim_merchants(merchant_id)
);

CREATE TABLE IF NOT EXISTS fact_monthly_billing (
    billing_id        INTEGER PRIMARY KEY,
    customer_id       INTEGER NOT NULL,
    month_key         TEXT NOT NULL,         -- YYYY-MM
    monthly_spend     REAL NOT NULL CHECK (monthly_spend >= 0),
    statement_balance REAL NOT NULL CHECK (statement_balance >= 0),
    payment_made      REAL NOT NULL CHECK (payment_made >= 0),
    utilization_pct   REAL NOT NULL CHECK (utilization_pct >= 0),
    dpd_bucket        TEXT NOT NULL CHECK (dpd_bucket IN ('Current', '30+ DPD', '60+ DPD', '90+ DPD')),
    UNIQUE (customer_id, month_key),
    FOREIGN KEY (customer_id) REFERENCES dim_customers(customer_id)
);

-- ==========================================
-- ANALYTICAL INDEXES
-- ==========================================

CREATE INDEX IF NOT EXISTS idx_txn_date_customer
    ON fact_transactions (date_key, customer_id);

CREATE INDEX IF NOT EXISTS idx_txn_customer_ts
    ON fact_transactions (customer_id, txn_timestamp);

CREATE INDEX IF NOT EXISTS idx_txn_merchant_fraud
    ON fact_transactions (merchant_id, is_fraud);

CREATE INDEX IF NOT EXISTS idx_billing_month_dpd
    ON fact_monthly_billing (month_key, dpd_bucket);

CREATE INDEX IF NOT EXISTS idx_billing_customer
    ON fact_monthly_billing (customer_id, month_key);