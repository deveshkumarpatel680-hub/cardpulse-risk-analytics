"""Generate deterministic synthetic credit-card portfolio data for CardPulse Analytics."""

from __future__ import annotations

import csv
import datetime as dt
import random
from collections import defaultdict
from pathlib import Path

SEED = 42
YEAR = 2025
NUM_CUSTOMERS = 2000
NUM_MERCHANTS = 120
BASE_TRANSACTIONS = 54000
FRAUD_BURST_EVENTS = 65  # Rapid 3-5 swipe fraud rings for SQL velocity detection

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


def write_csv(filename: str, fieldnames: list[str], rows: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / filename
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_dim_date(year: int) -> list[dict]:
    rows = []
    cur = dt.date(year, 1, 1)
    end = dt.date(year, 12, 31)
    while cur <= end:
        rows.append(
            {
                "date_key": int(cur.strftime("%Y%m%d")),
                "full_date": cur.isoformat(),
                "year": cur.year,
                "quarter": (cur.month - 1) // 3 + 1,
                "month": cur.month,
                "month_name": cur.strftime("%b"),
                "day_of_week": cur.strftime("%a"),
                "is_weekend": 1 if cur.weekday() >= 5 else 0,
            }
        )
        cur += dt.timedelta(days=1)
    return rows


def generate_dim_customers(rng: random.Random) -> list[dict]:
    age_bands = ["22-30", "31-40", "41-55", "56+"]
    age_weights = [0.34, 0.36, 0.21, 0.09]

    city_tiers = ["Tier 1", "Tier 2", "Tier 3"]
    city_weights = [0.55, 0.30, 0.15]

    segments = [
        ("Mass", "Classic", (40000, 120000), 0.42),
        ("Mass", "Gold", (100000, 220000), 0.18),
        ("Affluent", "Platinum", (220000, 450000), 0.28),
        ("HNI", "Signature", (500000, 900000), 0.12),
    ]
    seg_weights = [s[3] for s in segments]

    start_signup = dt.date(2021, 1, 1)
    rows = []
    for cid in range(1001, 1001 + NUM_CUSTOMERS):
        income_seg, card_tier, (low_lim, high_lim), _ = rng.choices(
            segments, weights=seg_weights, k=1
        )[0]
        credit_limit = round(rng.uniform(low_lim, high_lim) / 5000) * 5000
        signup = start_signup + dt.timedelta(days=rng.randint(0, 1450))
        rows.append(
            {
                "customer_id": cid,
                "age_band": rng.choices(age_bands, weights=age_weights, k=1)[0],
                "city_tier": rng.choices(city_tiers, weights=city_weights, k=1)[0],
                "income_segment": income_seg,
                "credit_limit": float(credit_limit),
                "card_tier": card_tier,
                "signup_date": signup.isoformat(),
            }
        )
    return rows


def generate_dim_merchants(rng: random.Random) -> list[dict]:
    mcc_profiles = [
        ("Groceries", "Low", 250, 3800, 0.20),
        ("Dining", "Low", 300, 4200, 0.16),
        ("Fuel", "Low", 500, 4500, 0.10),
        ("Utilities", "Low", 400, 6500, 0.09),
        ("Online Retail", "Medium", 600, 14000, 0.17),
        ("Entertainment", "Low", 350, 3500, 0.08),
        ("Travel & Airlines", "High", 3500, 48000, 0.09),
        ("Electronics", "High", 2500, 65000, 0.07),
        ("Luxury & Jewelry", "High", 8000, 95000, 0.04),
    ]
    prefixes = [
        "Apex", "Metro", "Prime", "Nova", "Urban", "Vertex", "Crest",
        "Summit", "Indigo", "Pulse", "Horizon", "Zenith", "Vanguard", "Aura",
    ]
    countries_high_risk = ["IN", "IN", "IN", "US", "SG", "AE", "GB"]

    rows = []
    mcc_weights = [p[4] for p in mcc_profiles]
    for mid in range(201, 201 + NUM_MERCHANTS):
        mcc, risk, _, _, _ = rng.choices(mcc_profiles, weights=mcc_weights, k=1)[0]
        if risk == "High":
            country = rng.choice(countries_high_risk)
        elif risk == "Medium":
            country = rng.choices(["IN", "US", "SG"], weights=[0.85, 0.09, 0.06], k=1)[0]
        else:
            country = "IN"

        name = f"{rng.choice(prefixes)} {mcc.split('&')[0].strip()} #{mid}"
        rows.append(
            {
                "merchant_id": mid,
                "merchant_name": name,
                "mcc_category": mcc,
                "country": country,
                "risk_tier": risk,
            }
        )
    return rows


def generate_fact_transactions(
    rng: random.Random,
    dates: list[dict],
    customers: list[dict],
    merchants: list[dict],
) -> list[dict]:
    ticket_ranges = {
        "Groceries": (250, 3800),
        "Dining": (300, 4200),
        "Fuel": (500, 4500),
        "Utilities": (400, 6500),
        "Online Retail": (600, 14000),
        "Entertainment": (350, 3500),
        "Travel & Airlines": (3500, 48000),
        "Electronics": (2500, 65000),
        "Luxury & Jewelry": (8000, 95000),
    }
    tier_spend_mult = {
        "Classic": 0.65,
        "Gold": 0.90,
        "Platinum": 1.25,
        "Signature": 1.85,
    }
    month_weights = {
        1: 0.88, 2: 0.84, 3: 0.96, 4: 0.94, 5: 0.98, 6: 0.95,
        7: 0.97, 8: 1.02, 9: 1.05, 10: 1.32, 11: 1.28, 12: 1.22,
    }
    date_weights = [
        month_weights[d["month"]] * (1.18 if d["is_weekend"] else 1.0)
        for d in dates
    ]
    cust_weights = [
        tier_spend_mult[c["card_tier"]] * rng.uniform(0.5, 1.6) for c in customers
    ]

    rows = []
    txn_id = 100001

    for _ in range(BASE_TRANSACTIONS):
        d = rng.choices(dates, weights=date_weights, k=1)[0]
        c = rng.choices(customers, weights=cust_weights, k=1)[0]
        m = rng.choice(merchants)

        low, high = ticket_ranges[m["mcc_category"]]
        base_amt = low + (high - low) * (rng.random() ** 2.2)
        amount = round(base_amt * tier_spend_mult[c["card_tier"]], 2)
        amount = max(120.0, min(amount, c["credit_limit"] * 0.45))

        if m["country"] != "IN":
            channel = "International"
        elif m["mcc_category"] in ("Online Retail", "Utilities", "Travel & Airlines"):
            channel = rng.choices(["Online CNP", "POS", "Contactless"], weights=[0.72, 0.18, 0.10], k=1)[0]
        else:
            channel = rng.choices(["POS", "Contactless", "Online CNP"], weights=[0.48, 0.34, 0.18], k=1)[0]

        fraud_prob = 0.0005
        if m["risk_tier"] == "High":
            fraud_prob += 0.0045
        elif m["risk_tier"] == "Medium":
            fraud_prob += 0.0014
        if channel == "International":
            fraud_prob += 0.0075
        elif channel == "Online CNP":
            fraud_prob += 0.0022
        if amount > 25000:
            fraud_prob += 0.0030

        is_fraud = 1 if rng.random() < fraud_prob else 0
        declined = 1 if (is_fraud and rng.random() < 0.35) or (not is_fraud and rng.random() < 0.012) else 0

        hour = rng.choices(range(24), weights=[1]*6 + [3]*4 + [6]*11 + [3]*3, k=1)[0]
        minute = rng.randint(0, 59)
        second = rng.randint(0, 59)
        ts = f"{d['full_date']} {hour:02d}:{minute:02d}:{second:02d}"

        rows.append(
            {
                "txn_id": txn_id,
                "date_key": d["date_key"],
                "txn_timestamp": ts,
                "customer_id": c["customer_id"],
                "merchant_id": m["merchant_id"],
                "amount": amount,
                "channel": channel,
                "is_fraud": is_fraud,
                "declined_flag": declined,
            }
        )
        txn_id += 1

    # Inject explicit velocity fraud bursts (3-5 swipes within 10 mins, same calendar day)
    high_risk_merchants = [m for m in merchants if m["risk_tier"] == "High"]
    for _ in range(FRAUD_BURST_EVENTS):
        d = rng.choice(dates)
        c = rng.choice(customers)
        start_time = dt.datetime.strptime(
            f"{d['full_date']} {rng.randint(0, 22):02d}:{rng.randint(0, 40):02d}:00",
            "%Y-%m-%d %H:%M:%S",
        )
        burst_count = rng.randint(3, 5)
        for step in range(burst_count):
            m = rng.choice(high_risk_merchants)
            ts = (start_time + dt.timedelta(seconds=step * rng.randint(45, 160))).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            amount = round(rng.uniform(14000, 52000), 2)
            rows.append(
                {
                    "txn_id": txn_id,
                    "date_key": d["date_key"],
                    "txn_timestamp": ts,
                    "customer_id": c["customer_id"],
                    "merchant_id": m["merchant_id"],
                    "amount": amount,
                    "channel": "International" if m["country"] != "IN" else "Online CNP",
                    "is_fraud": 1,
                    "declined_flag": 1 if step >= 3 and rng.random() < 0.6 else 0,
                }
            )
            txn_id += 1

    rows.sort(key=lambda r: (r["txn_timestamp"], r["txn_id"]))
    for idx, row in enumerate(rows, start=100001):
        row["txn_id"] = idx
    return rows


def generate_fact_monthly_billing(
    rng: random.Random,
    customers: list[dict],
    transactions: list[dict],
) -> list[dict]:
    approved_spend: dict[tuple[int, str], float] = defaultdict(float)
    for t in transactions:
        if t["declined_flag"] == 0:
            month_key = t["txn_timestamp"][:7]
            approved_spend[(t["customer_id"], month_key)] += t["amount"]

    months = [f"{YEAR}-{m:02d}" for m in range(1, 13)]
    dpd_states = ["Current", "30+ DPD", "60+ DPD", "90+ DPD"]

    rows = []
    billing_id = 1
    for c in customers:
        cid = c["customer_id"]
        limit = c["credit_limit"]
        seg = c["income_segment"]

        if seg == "Mass":
            persona = rng.choices(["transactor", "revolver", "stressed"], weights=[0.52, 0.34, 0.14], k=1)[0]
        elif seg == "Affluent":
            persona = rng.choices(["transactor", "revolver", "stressed"], weights=[0.68, 0.25, 0.07], k=1)[0]
        else:
            persona = rng.choices(["transactor", "revolver", "stressed"], weights=[0.80, 0.16, 0.04], k=1)[0]

        if persona == "stressed":
            carried_bal = rng.uniform(limit * 0.55, limit * 0.90)
        elif persona == "revolver":
            carried_bal = rng.uniform(limit * 0.15, limit * 0.55)
        else:
            carried_bal = 0.0
        dpd_idx = 0

        for mkey in months:
            m_spend = round(approved_spend[(cid, mkey)], 2)
            stmt_bal = round(min(carried_bal + m_spend, limit * 1.15), 2)
            util_pct = round((stmt_bal / limit) * 100.0, 2)

            if stmt_bal == 0:
                payment = 0.0
                dpd_idx = 0
            elif persona == "transactor":
                payment = stmt_bal
                dpd_idx = 0
            elif persona == "revolver":
                if util_pct > 70 and rng.random() < 0.12:
                    payment = round(stmt_bal * rng.uniform(0.0, 0.04), 2)
                    dpd_idx = min(dpd_idx + 1, 2)
                else:
                    payment = round(stmt_bal * rng.uniform(0.30, 0.75), 2)
                    dpd_idx = max(0, dpd_idx - 1)
            else:
                miss_prob = 0.42 if util_pct >= 65 else 0.22
                if rng.random() < miss_prob:
                    payment = round(stmt_bal * rng.uniform(0.0, 0.03), 2)
                    dpd_idx = min(dpd_idx + 1, 3)
                else:
                    payment = round(stmt_bal * rng.uniform(0.15, 0.45), 2)
                    if rng.random() < 0.30:
                        dpd_idx = max(0, dpd_idx - 1)

            carried_bal = max(0.0, (stmt_bal - payment) * (1.028 if dpd_idx > 0 else 1.015))

            rows.append(
                {
                    "billing_id": billing_id,
                    "customer_id": cid,
                    "month_key": mkey,
                    "monthly_spend": m_spend,
                    "statement_balance": stmt_bal,
                    "payment_made": payment,
                    "utilization_pct": util_pct,
                    "dpd_bucket": dpd_states[dpd_idx],
                }
            )
            billing_id += 1

    return rows


def main() -> None:
    rng = random.Random(SEED)

    dates = generate_dim_date(YEAR)
    customers = generate_dim_customers(rng)
    merchants = generate_dim_merchants(rng)
    transactions = generate_fact_transactions(rng, dates, customers, merchants)
    billing = generate_fact_monthly_billing(rng, customers, transactions)

    write_csv(
        "dim_date.csv",
        ["date_key", "full_date", "year", "quarter", "month", "month_name", "day_of_week", "is_weekend"],
        dates,
    )
    write_csv(
        "dim_customers.csv",
        ["customer_id", "age_band", "city_tier", "income_segment", "credit_limit", "card_tier", "signup_date"],
        customers,
    )
    write_csv(
        "dim_merchants.csv",
        ["merchant_id", "merchant_name", "mcc_category", "country", "risk_tier"],
        merchants,
    )
    write_csv(
        "fact_transactions.csv",
        ["txn_id", "date_key", "txn_timestamp", "customer_id", "merchant_id", "amount", "channel", "is_fraud", "declined_flag"],
        transactions,
    )
    write_csv(
        "fact_monthly_billing.csv",
        ["billing_id", "customer_id", "month_key", "monthly_spend", "statement_balance", "payment_made", "utilization_pct", "dpd_bucket"],
        billing,
    )

    print(
        f"Generated dataset in {DATA_DIR}:\n"
        f"  dim_date:             {len(dates):,} rows\n"
        f"  dim_customers:        {len(customers):,} rows\n"
        f"  dim_merchants:        {len(merchants):,} rows\n"
        f"  fact_transactions:    {len(transactions):,} rows\n"
        f"  fact_monthly_billing: {len(billing):,} rows"
    )


if __name__ == "__main__":
    main()