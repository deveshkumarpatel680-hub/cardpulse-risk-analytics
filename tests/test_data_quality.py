"""Automated data quality and analytical SQL verification suite for CardPulse."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "cardpulse.db"
SQL_DIR = ROOT_DIR / "sql"


@pytest.fixture(scope="module")
def db_conn() -> sqlite3.Connection:
    assert DB_PATH.exists(), f"Warehouse database missing at {DB_PATH}. Run build_warehouse.py first."
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    yield conn
    conn.close()


def test_star_schema_row_counts(db_conn: sqlite3.Connection) -> None:
    counts = {
        table: db_conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in [
            "dim_date",
            "dim_customers",
            "dim_merchants",
            "fact_transactions",
            "fact_monthly_billing",
        ]
    }
    assert counts["dim_date"] == 365
    assert counts["dim_customers"] == 2000
    assert counts["dim_merchants"] == 120
    assert counts["fact_transactions"] >= 54000
    assert counts["fact_monthly_billing"] == 24000


def test_foreign_key_integrity(db_conn: sqlite3.Connection) -> None:
    violations = db_conn.execute("PRAGMA foreign_key_check;").fetchall()
    assert violations == [], f"Foreign key violations found: {violations}"


def test_no_nulls_in_critical_columns(db_conn: sqlite3.Connection) -> None:
    checks = [
        ("fact_transactions", ["txn_id", "date_key", "customer_id", "merchant_id", "amount", "channel", "is_fraud"]),
        ("fact_monthly_billing", ["billing_id", "customer_id", "month_key", "monthly_spend", "statement_balance", "utilization_pct", "dpd_bucket"]),
        ("dim_customers", ["customer_id", "income_segment", "credit_limit", "card_tier"]),
        ("dim_merchants", ["merchant_id", "mcc_category", "risk_tier"]),
    ]
    for table, columns in checks:
        for col in columns:
            null_count = db_conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {col} IS NULL"
            ).fetchone()[0]
            assert null_count == 0, f"Unexpected NULLs in {table}.{col}: {null_count}"


def test_cross_fact_spend_reconciliation(db_conn: sqlite3.Connection) -> None:
    """Approved spend in fact_transactions must reconcile with fact_monthly_billing.monthly_spend."""
    txn_spend = db_conn.execute(
        "SELECT SUM(amount) FROM fact_transactions WHERE declined_flag = 0"
    ).fetchone()[0]
    billing_spend = db_conn.execute(
        "SELECT SUM(monthly_spend) FROM fact_monthly_billing"
    ).fetchone()[0]

    assert abs(txn_spend - billing_spend) < 50.0, (
        f"Spend reconciliation drift too high: txns={txn_spend:.2f}, billing={billing_spend:.2f}"
    )


def test_executive_kpi_sql(db_conn: sqlite3.Connection) -> None:
    query = (SQL_DIR / "02_kpi_executive.sql").read_text(encoding="utf-8-sig")
    rows = db_conn.execute(query).fetchall()

    assert len(rows) == 12, f"Expected 12 monthly rows, got {len(rows)}"
    assert rows[0]["month_key"] == "2025-01"
    assert rows[0]["mom_spend_growth_pct"] is None
    assert all(r["mom_spend_growth_pct"] is not None for r in rows[1:])
    assert all(r["approved_spend_m"] > 0 for r in rows)
    # Peak festive month (Oct or Nov) should rank #1 in spend
    top_month = next(r["month_name"] for r in rows if r["spend_rank"] == 1)
    assert top_month in ("Oct", "Nov", "Dec"), f"Unexpected peak spend month: {top_month}"


def test_fraud_velocity_sql(db_conn: sqlite3.Connection) -> None:
    query = (SQL_DIR / "03_fraud_velocity.sql").read_text(encoding="utf-8-sig")
    rows = db_conn.execute(query).fetchall()

    assert len(rows) >= 50, f"Expected at least 50 detected velocity bursts, got {len(rows)}"
    total_rapid = sum(r["rapid_swipe_count"] for r in rows)
    total_fraud = sum(r["confirmed_fraud_swipes"] for r in rows)
    precision = total_fraud / total_rapid
    assert precision >= 0.85, f"Velocity rule fraud precision too low: {precision:.2%}"


def test_cohort_delinquency_sql(db_conn: sqlite3.Connection) -> None:
    query = (SQL_DIR / "04_cohort_delinquency.sql").read_text(encoding="utf-8-sig")
    rows = db_conn.execute(query).fetchall()

    assert len(rows) == 9, f"Expected 3 income segments x 3 utilization bands = 9 rows, got {len(rows)}"
    total_share = sum(r["portfolio_risk_share_pct"] for r in rows)
    assert 99.0 <= total_share <= 101.0, f"Portfolio risk share should sum to ~100%, got {total_share}"

    # High utilization (>70%) should exhibit higher 30+ DPD delinquency than Low (<30%)
    low_rates = [r["dpd_30_plus_rate_pct"] for r in rows if r["utilization_band"].startswith("1.")]
    high_rates = [r["dpd_30_plus_rate_pct"] for r in rows if r["utilization_band"].startswith("3.")]
    assert (sum(high_rates) / len(high_rates)) > (sum(low_rates) / len(low_rates))