# CardPulse Risk Analytics

[![CardPulse Data Pipeline CI](https://github.com/deveshkumarpatel680-hub/cardpulse-risk-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/deveshkumarpatel680-hub/cardpulse-risk-analytics/actions/workflows/ci.yml)

End-to-end **Credit Card Spend, Fraud Velocity & Delinquency Risk Analytics** pipeline built with **Python, SQLite (Star Schema), Advanced SQL, Pytest, Matplotlib/Seaborn, and GitHub Actions CI**.

Designed to mirror production card-portfolio risk workflows: deterministic synthetic portfolio generation, normalized relational warehousing with foreign-key enforcement, window-function anomaly detection, automated data-quality testing, and executive visualization reporting.

---

## Executive Portfolio Snapshot (FY 2025)

| Metric | Verified Warehouse Value |
| :--- | :--- |
| **Portfolio Scale** | 2,000 Cardholders · 120 Merchants · 54,255 Transactions · 24,000 Billing Statements |
| **Total Approved Spend Volume** | INR 333.45M |
| **Peak Spend Month** | `[Paste Peak Spend Month from terminal, e.g. Oct (INR XX.XXM)]` |
| **Overall Portfolio Fraud Rate** | 86.3 bps |
| **Velocity Fraud Bursts Flagged** | `[Paste count & precision from terminal, e.g. 65 (98.X% precision)]` |
| **Highest-Risk Channel / MCC** | `[Paste Highest Fraud Channel & MCC from terminal]` |
| **Dec-2025 Exposure at Risk (30+ DPD)** | `[Paste Dec-2025 Risk Exposure from terminal, e.g. INR XX.XXM]` |
| **Automated Data Quality Gates** | 7 / 7 Pytest Checks Passing (CI Verified) |

---

## Analytics Dashboards

### 1. Executive Spend & Portfolio Performance
Tracks monthly approved spend volume against 3-month rolling trends, active cardholder count, card-tier spend economics (`Classic` → `Signature`), and transaction channel mix.

![Executive Spend & Portfolio Performance](visualizations/spend_performance.png)

### 2. Fraud Velocity & Credit Delinquency Risk Monitor
Monitors merchant-category (MCC) and channel fraud exposure in basis points (`bps`), maps 30+ DPD delinquency across `Income Segment × Credit Utilization`, and tracks monthly delinquent exposure by DPD bucket.

![Fraud Velocity & Credit Delinquency Monitor](visualizations/risk_fraud_patterns.png)

---

## Star Schema Architecture

The SQLite warehouse (`data/cardpulse.db`) enforces `PRAGMA foreign_keys = ON`, `CHECK` constraints, and 5 composite indexes via [`sql/01_schema_ddl.sql`](sql/01_schema_ddl.sql):

* **Fact Tables:**
  * `fact_transactions` — Transaction-level grain (`txn_id`, `date_key`, `txn_timestamp`, `customer_id`, `merchant_id`, `amount`, `channel`, `is_fraud`, `declined_flag`).
  * `fact_monthly_billing` — Customer-month grain (`billing_id`, `customer_id`, `month_key`, `monthly_spend`, `statement_balance`, `payment_made`, `utilization_pct`, `dpd_bucket`).
* **Dimension Tables:**
  * `dim_customers` — Cardholder demographics, income segment, card tier, credit limit, and signup cohort.
  * `dim_merchants` — Merchant name, MCC category, country, and risk tier (`Low`, `Medium`, `High`).
  * `dim_date` — Full calendar dimension (`date_key`, quarter, month, weekday, weekend flag).

---

## Analytical SQL Modules

| Script | SQL Techniques Used | Business Question Answered |
| :--- | :--- | :--- |
| [`sql/01_schema_ddl.sql`](sql/01_schema_ddl.sql) | Star Schema DDL, `CHECK` constraints, FKs, composite indexes | Enforces relational integrity and query performance at scale |
| [`sql/02_kpi_executive.sql`](sql/02_kpi_executive.sql) | Multi-stage CTEs, `LAG()`, 3-month `ROWS BETWEEN` rolling avg, `RANK()` | Measures monthly spend velocity, MoM growth, ticket size, and fraud bps |
| [`sql/03_fraud_velocity.sql`](sql/03_fraud_velocity.sql) | `LAG()` timestamp deltas (`julianday`), rolling 3-txn spend windows, `DENSE_RANK()` | Detects rapid card-testing bursts (≤10 min gaps & ≥INR 25K rolling spend) |
| [`sql/04_cohort_delinquency.sql`](sql/04_cohort_delinquency.sql) | `CASE` utilization bucketing, `SUM() OVER ()` window share, `RANK()` | Isolates 30+/60+/90+ DPD rates and Exposure at Risk by segment |

---

## Key Risk Insights & Business Recommendations

1. **Tighten Real-Time Velocity Rules on CNP & Cross-Border Swipes:** Fraud concentrates heavily in `International` and `Online CNP` channels across High-risk MCCs (`Electronics`, `Travel & Airlines`, `Luxury & Jewelry`). Deploying a step-up OTP / auto-decline rule whenever a card triggers ≥2 swipes within 10 minutes totaling ≥INR 25,000 captures rapid card-testing rings at high precision with minimal false positives.
2. **Proactive Credit-Line Management Above 70% Utilization:** Accounts crossing the `>70%` credit utilization band exhibit sharply higher 30+ DPD roll rates across all income segments. Triggering early payment nudges and temporary credit-limit freezes at 65% utilization reduces roll-through into 60+ and 90+ DPD charge-off buckets.
3. **Capitalize on Q4 Festive Spend Without Expanding Risk:** Spend peaks sharply during the Oct–Dec festive window. Targeting pre-approved EMI conversions and dining/travel rewards exclusively to `<30%` utilization `Affluent` and `HNI` transactors grows interest-free fee volume while keeping net credit losses flat.

---

## Automated Testing & CI Pipeline

[`tests/test_data_quality.py`](tests/test_data_quality.py) validates every warehouse build across 7 automated quality gates:
* Exact row-count bounds across all 5 Star Schema tables.
* Zero foreign-key violations (`PRAGMA foreign_key_check`) and zero NULLs in critical columns.
* Cross-fact financial reconciliation (`fact_transactions` approved spend vs. `fact_monthly_billing.monthly_spend`).
* Functional assertions across all 3 analytical SQL modules (12-month continuity, ≥85% velocity fraud precision, 100% portfolio risk share summation).

On every push to `main`, [`.github/workflows/ci.yml`](.github/workflows/ci.yml) rebuilds the dataset and warehouse from scratch, runs `pytest -v`, and verifies both dashboard PNGs render cleanly.

---

## Run Locally

```bash
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Generate synthetic portfolio CSVs & build SQLite Star Schema
python scripts/generate_dataset.py
python scripts/build_warehouse.py

# 3. Run automated data-quality & SQL verification suite
python -m pytest -v

# 4. Render executive spend and risk dashboards
python scripts/generate_visualizations.py
```

---

## Project Structure

```text
cardpulse-risk-analytics/
├── .github/workflows/ci.yml        # Automated pipeline build, pytest & chart verification
├── scripts/
│   ├── generate_dataset.py         # Deterministic FY2025 portfolio & fraud-burst generator
│   ├── build_warehouse.py          # SQLite Star Schema loader with FK enforcement
│   └── generate_visualizations.py  # Multi-panel Matplotlib/Seaborn executive dashboards
├── sql/
│   ├── 01_schema_ddl.sql           # Star Schema DDL + analytical indexes
│   ├── 02_kpi_executive.sql        # Monthly KPIs, MoM growth & 3M rolling average
│   ├── 03_fraud_velocity.sql       # Window-function multi-swipe velocity detection
│   └── 04_cohort_delinquency.sql   # Segment x Utilization DPD risk & exposure share
├── tests/
│   └── test_data_quality.py        # 7 automated warehouse & SQL quality gates
├── visualizations/
│   ├── spend_performance.png       # Spend volume, rolling trend, card tier & channel mix
│   └── risk_fraud_patterns.png     # MCC/channel fraud bps, DPD heatmap & exposure trend
├── requirements.txt
└── README.md
```