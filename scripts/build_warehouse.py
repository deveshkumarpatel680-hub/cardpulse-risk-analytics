"""Load generated CSVs into the CardPulse SQLite Star Schema warehouse."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DDL_PATH = ROOT_DIR / "sql" / "01_schema_ddl.sql"
DB_PATH = DATA_DIR / "cardpulse.db"


def load_csv(
    conn: sqlite3.Connection,
    csv_name: str,
    table: str,
    columns: list[str],
    casters: list,
) -> int:
    path = DATA_DIR / csv_name
    placeholders = ", ".join(["?"] * len(columns))
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"

    with path.open("r", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        records = [
            tuple(cast(row[col]) for col, cast in zip(columns, casters))
            for row in reader
        ]

    conn.executemany(sql, records)
    return len(records)


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    ddl = DDL_PATH.read_text(encoding="utf-8-sig")

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(ddl)

        counts = {}
        counts["dim_date"] = load_csv(
            conn,
            "dim_date.csv",
            "dim_date",
            ["date_key", "full_date", "year", "quarter", "month", "month_name", "day_of_week", "is_weekend"],
            [int, str, int, int, int, str, str, int],
        )
        counts["dim_customers"] = load_csv(
            conn,
            "dim_customers.csv",
            "dim_customers",
            ["customer_id", "age_band", "city_tier", "income_segment", "credit_limit", "card_tier", "signup_date"],
            [int, str, str, str, float, str, str],
        )
        counts["dim_merchants"] = load_csv(
            conn,
            "dim_merchants.csv",
            "dim_merchants",
            ["merchant_id", "merchant_name", "mcc_category", "country", "risk_tier"],
            [int, str, str, str, str],
        )
        counts["fact_transactions"] = load_csv(
            conn,
            "fact_transactions.csv",
            "fact_transactions",
            ["txn_id", "date_key", "txn_timestamp", "customer_id", "merchant_id", "amount", "channel", "is_fraud", "declined_flag"],
            [int, int, str, int, int, float, str, int, int],
        )
        counts["fact_monthly_billing"] = load_csv(
            conn,
            "fact_monthly_billing.csv",
            "fact_monthly_billing",
            ["billing_id", "customer_id", "month_key", "monthly_spend", "statement_balance", "payment_made", "utilization_pct", "dpd_bucket"],
            [int, int, str, float, float, float, float, str],
        )

        cur = conn.execute(
            """
            SELECT
                ROUND(SUM(CASE WHEN declined_flag = 0 THEN amount ELSE 0 END) / 1e6, 2) AS approved_spend_m,
                ROUND(10000.0 * SUM(is_fraud) / COUNT(*), 1) AS fraud_bps,
                COUNT(*) AS total_txns
            FROM fact_transactions
            """
        )
        spend_m, fraud_bps, total_txns = cur.fetchone()

        dpd_cur = conn.execute(
            """
            SELECT ROUND(100.0 * SUM(CASE WHEN dpd_bucket != 'Current' THEN 1 ELSE 0 END) / COUNT(*), 2)
            FROM fact_monthly_billing
            WHERE month_key = '2025-12'
            """
        )
        dec_dpd_pct = dpd_cur.fetchone()[0]

    print(f"Built SQLite warehouse at {DB_PATH}")
    for table, cnt in counts.items():
        print(f"  {table:22s}: {cnt:,} rows")
    print("\nWarehouse Sanity Metrics:")
    print(f"  Approved Spend Volume : INR {spend_m:.2f}M across {total_txns:,} transactions")
    print(f"  Portfolio Fraud Rate  : {fraud_bps:.1f} bps")
    print(f"  Dec-2025 30+ DPD Rate : {dec_dpd_pct:.2f}%")


if __name__ == "__main__":
    main()