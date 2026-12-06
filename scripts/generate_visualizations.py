"""Generate multi-panel executive spend, fraud, and credit-risk dashboards from SQLite."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Headless backend for GitHub Actions CI & Windows CLI

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "cardpulse.db"
SQL_DIR = ROOT_DIR / "sql"
OUT_DIR = ROOT_DIR / "visualizations"

# Clean executive dark-slate styling
BG_DARK = "#0F172A"
PANEL_BG = "#1E293B"
TEXT_MAIN = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
GRID_COLOR = "#334155"
ACCENT_CYAN = "#38BDF8"
ACCENT_TEAL = "#2DD4BF"
ACCENT_AMBER = "#F59E0B"
ACCENT_CORAL = "#F43F5E"
ACCENT_INDIGO = "#818CF8"


def configure_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": BG_DARK,
            "axes.facecolor": PANEL_BG,
            "axes.edgecolor": GRID_COLOR,
            "axes.labelcolor": TEXT_MAIN,
            "text.color": TEXT_MAIN,
            "xtick.color": TEXT_MUTED,
            "ytick.color": TEXT_MUTED,
            "grid.color": GRID_COLOR,
            "grid.linestyle": "--",
            "grid.alpha": 0.45,
            "font.family": "DejaVu Sans",
        }
    )


def load_sql_df(conn: sqlite3.Connection, sql_filename: str) -> pd.DataFrame:
    query = (SQL_DIR / sql_filename).read_text(encoding="utf-8-sig")
    return pd.read_sql_query(query, conn)


def render_spend_dashboard(conn: sqlite3.Connection, kpi_df: pd.DataFrame) -> dict:
    tier_df = pd.read_sql_query(
        """
        SELECT
            c.card_tier,
            ROUND(SUM(CASE WHEN t.declined_flag = 0 THEN t.amount ELSE 0 END) / 1e6, 2) AS spend_m,
            ROUND(AVG(CASE WHEN t.declined_flag = 0 THEN t.amount END), 0) AS avg_ticket,
            COUNT(DISTINCT t.customer_id) AS cardholders
        FROM fact_transactions t
        JOIN dim_customers c ON t.customer_id = c.customer_id
        GROUP BY c.card_tier
        ORDER BY spend_m DESC
        """,
        conn,
    )

    channel_df = pd.read_sql_query(
        """
        SELECT
            channel,
            COUNT(*) AS txn_count,
            ROUND(SUM(CASE WHEN declined_flag = 0 THEN amount ELSE 0 END) / 1e6, 2) AS spend_m
        FROM fact_transactions
        GROUP BY channel
        ORDER BY spend_m DESC
        """,
        conn,
    )

    total_spend_m = kpi_df["approved_spend_m"].sum()
    avg_active_cards = int(round(kpi_df["active_cards"].mean()))
    overall_avg_ticket = (
        (kpi_df["approved_spend_m"] * 1e6).sum() / kpi_df["approved_txns"].sum()
    )
    peak_row = kpi_df.loc[kpi_df["approved_spend_m"].idxmax()]

    fig = plt.figure(figsize=(15, 9), dpi=160)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0], hspace=0.35, wspace=0.26)

    fig.suptitle(
        "CardPulse Analytics — Executive Spend & Portfolio Performance (FY 2025)",
        fontsize=16,
        fontweight="bold",
        y=0.96,
        color=TEXT_MAIN,
    )
    fig.text(
        0.5,
        0.918,
        f"Total Approved Spend: INR {total_spend_m:.2f}M   |   Avg Monthly Active Cards: {avg_active_cards:,}   |   "
        f"Avg Ticket: INR {overall_avg_ticket:,.0f}   |   Peak Month: {peak_row['month_name']} (INR {peak_row['approved_spend_m']:.2f}M)",
        ha="center",
        fontsize=10.5,
        color=ACCENT_CYAN,
        fontweight="semibold",
    )

    # Panel 1 (Top Full Width): Monthly Spend Bars + 3M Rolling Avg + Active Cards
    ax1 = fig.add_subplot(gs[0, :])
    bars = ax1.bar(
        kpi_df["month_name"],
        kpi_df["approved_spend_m"],
        color=ACCENT_CYAN,
        alpha=0.82,
        width=0.58,
        label="Monthly Approved Spend (INR M)",
    )
    ax1.plot(
        kpi_df["month_name"],
        kpi_df["rolling_3m_spend_m"],
        color=ACCENT_AMBER,
        linewidth=2.4,
        marker="o",
        markersize=5,
        label="3-Month Rolling Avg (INR M)",
    )
    for bar, val in zip(bars, kpi_df["approved_spend_m"]):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.6,
            f"{val:.1f}M",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=TEXT_MAIN,
        )

    ax1.set_title("Monthly Approved Spend Volume, 3M Rolling Trend & Active Cardholders", fontsize=12, fontweight="bold", pad=10)
    ax1.set_ylabel("Approved Spend (INR Millions)")
    ax1.set_ylim(0, kpi_df["approved_spend_m"].max() * 1.22)
    ax1.grid(axis="y")

    ax1_r = ax1.twinx()
    ax1_r.plot(
        kpi_df["month_name"],
        kpi_df["active_cards"],
        color=ACCENT_TEAL,
        linewidth=2.0,
        linestyle="--",
        marker="s",
        markersize=4.5,
        label="Active Cards",
    )
    ax1_r.set_ylabel("Monthly Active Cards", color=ACCENT_TEAL)
    ax1_r.tick_params(axis="y", colors=ACCENT_TEAL)
    ax1_r.spines["top"].set_visible(False)
    ax1_r.spines["right"].set_color(ACCENT_TEAL)
    ax1_r.set_ylim(kpi_df["active_cards"].min() * 0.90, kpi_df["active_cards"].max() * 1.06)

    lines_1, labels_1 = ax1.get_legend_handles_labels()
    lines_2, labels_2 = ax1_r.get_legend_handles_labels()
    ax1.legend(lines_1 + lines_2, labels_1 + labels_2, loc="upper left", frameon=True, facecolor=BG_DARK, edgecolor=GRID_COLOR, fontsize=9)

    # Panel 2 (Bottom Left): Spend by Card Tier
    ax2 = fig.add_subplot(gs[1, 0])
    tier_order = ["Classic", "Gold", "Platinum", "Signature"]
    tier_df = tier_df.set_index("card_tier").reindex(tier_order).reset_index()
    tier_colors = [ACCENT_INDIGO, ACCENT_CYAN, ACCENT_TEAL, ACCENT_AMBER]
    bars2 = ax2.bar(tier_df["card_tier"], tier_df["spend_m"], color=tier_colors, width=0.55)
    for bar, (_, row) in zip(bars2, tier_df.iterrows()):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            row["spend_m"] + 1.8,
            f"INR {row['spend_m']:.1f}M\n(Avg {row['avg_ticket']:,.0f})",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=TEXT_MAIN,
        )
    ax2.set_title("Approved Spend & Avg Ticket by Card Tier", fontsize=11.5, fontweight="bold", pad=10)
    ax2.set_ylabel("Approved Spend (INR Millions)")
    ax2.set_ylim(0, tier_df["spend_m"].max() * 1.25)
    ax2.grid(axis="y")

    # Panel 3 (Bottom Right): Spend Share by Channel
    ax3 = fig.add_subplot(gs[1, 1])
    ch_colors = [ACCENT_CYAN, ACCENT_TEAL, ACCENT_INDIGO, ACCENT_CORAL]
    bars3 = ax3.barh(channel_df["channel"], channel_df["spend_m"], color=ch_colors[: len(channel_df)], height=0.55)
    ax3.invert_yaxis()
    total_ch_spend = channel_df["spend_m"].sum()
    for bar, val in zip(bars3, channel_df["spend_m"]):
        pct = 100.0 * val / total_ch_spend
        ax3.text(
            val + 1.5,
            bar.get_y() + bar.get_height() / 2,
            f"INR {val:.1f}M ({pct:.1f}%)",
            va="center",
            ha="left",
            fontsize=9,
            color=TEXT_MAIN,
        )
    ax3.set_title("Spend Distribution by Transaction Channel", fontsize=11.5, fontweight="bold", pad=10)
    ax3.set_xlabel("Approved Spend (INR Millions)")
    ax3.set_xlim(0, channel_df["spend_m"].max() * 1.35)
    ax3.grid(axis="x")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "spend_performance.png"
    fig.savefig(out_path, bbox_inches="tight", facecolor=BG_DARK)
    plt.close(fig)

    return {
        "total_spend_m": round(total_spend_m, 2),
        "avg_active_cards": avg_active_cards,
        "overall_avg_ticket": round(overall_avg_ticket, 2),
        "peak_month": f"{peak_row['month_name']} (INR {peak_row['approved_spend_m']:.2f}M)",
        "out_path": out_path,
    }


def render_risk_fraud_dashboard(
    conn: sqlite3.Connection,
    velocity_df: pd.DataFrame,
    cohort_df: pd.DataFrame,
) -> dict:
    mcc_df = pd.read_sql_query(
        """
        SELECT
            m.mcc_category,
            m.risk_tier,
            COUNT(*) AS txns,
            SUM(t.is_fraud) AS fraud_txns,
            ROUND(10000.0 * SUM(t.is_fraud) / COUNT(*), 1) AS fraud_bps
        FROM fact_transactions t
        JOIN dim_merchants m ON t.merchant_id = m.merchant_id
        GROUP BY m.mcc_category, m.risk_tier
        ORDER BY fraud_bps DESC
        """,
        conn,
    )

    channel_fraud_df = pd.read_sql_query(
        """
        SELECT
            channel,
            COUNT(*) AS txns,
            SUM(is_fraud) AS fraud_txns,
            ROUND(10000.0 * SUM(is_fraud) / COUNT(*), 1) AS fraud_bps
        FROM fact_transactions
        GROUP BY channel
        ORDER BY fraud_bps DESC
        """,
        conn,
    )

    dpd_trend_df = pd.read_sql_query(
        """
        SELECT
            month_key,
            ROUND(SUM(CASE WHEN dpd_bucket = '30+ DPD' THEN statement_balance ELSE 0 END) / 1e6, 2) AS dpd_30_m,
            ROUND(SUM(CASE WHEN dpd_bucket = '60+ DPD' THEN statement_balance ELSE 0 END) / 1e6, 2) AS dpd_60_m,
            ROUND(SUM(CASE WHEN dpd_bucket = '90+ DPD' THEN statement_balance ELSE 0 END) / 1e6, 2) AS dpd_90_m
        FROM fact_monthly_billing
        GROUP BY month_key
        ORDER BY month_key
        """,
        conn,
    )

    overall_fraud_bps = conn.execute(
        "SELECT ROUND(10000.0 * SUM(is_fraud) / COUNT(*), 1) FROM fact_transactions"
    ).fetchone()[0]
    dec_exposure_m = conn.execute(
        """
        SELECT ROUND(SUM(CASE WHEN dpd_bucket != 'Current' THEN statement_balance ELSE 0 END) / 1e6, 2)
        FROM fact_monthly_billing
        WHERE month_key = '2025-12'
        """
    ).fetchone()[0]
    velocity_events = len(velocity_df)
    velocity_precision = (
        100.0 * velocity_df["confirmed_fraud_swipes"].sum() / velocity_df["rapid_swipe_count"].sum()
        if len(velocity_df)
        else 0.0
    )

    fig = plt.figure(figsize=(15.5, 9.5), dpi=160)
    gs = fig.add_gridspec(2, 2, hspace=0.38, wspace=0.28)

    fig.suptitle(
        "CardPulse Analytics — Fraud Velocity & Credit Delinquency Risk Monitor (FY 2025)",
        fontsize=16,
        fontweight="bold",
        y=0.96,
        color=TEXT_MAIN,
    )
    fig.text(
        0.5,
        0.918,
        f"Portfolio Fraud Rate: {overall_fraud_bps:.1f} bps   |   Velocity Bursts Flagged: {velocity_events} ({velocity_precision:.1f}% Precision)   |   "
        f"Dec-2025 Exposure at Risk (30+ DPD): INR {dec_exposure_m:.2f}M",
        ha="center",
        fontsize=10.5,
        color=ACCENT_AMBER,
        fontweight="semibold",
    )

    # Panel 1 (Top Left): Fraud Rate (bps) by MCC Category
    ax1 = fig.add_subplot(gs[0, 0])
    risk_palette = {"High": ACCENT_CORAL, "Medium": ACCENT_AMBER, "Low": ACCENT_TEAL}
    bar_colors = [risk_palette[r] for r in mcc_df["risk_tier"]]
    bars1 = ax1.barh(mcc_df["mcc_category"], mcc_df["fraud_bps"], color=bar_colors, height=0.62)
    ax1.invert_yaxis()
    for bar, val in zip(bars1, mcc_df["fraud_bps"]):
        ax1.text(
            val + 3.0,
            bar.get_y() + bar.get_height() / 2,
            f"{val:.1f} bps",
            va="center",
            ha="left",
            fontsize=8.5,
            color=TEXT_MAIN,
        )
    ax1.set_title("Fraud Exposure (bps) by Merchant Category (Color = Risk Tier)", fontsize=11, fontweight="bold", pad=10)
    ax1.set_xlabel("Fraud Rate (Basis Points)")
    ax1.set_xlim(0, mcc_df["fraud_bps"].max() * 1.24)
    ax1.grid(axis="x")

    # Panel 2 (Top Right): Fraud Rate (bps) by Channel
    ax2 = fig.add_subplot(gs[0, 1])
    ch_palette = [ACCENT_CORAL, ACCENT_AMBER, ACCENT_CYAN, ACCENT_TEAL]
    bars2 = ax2.bar(channel_fraud_df["channel"], channel_fraud_df["fraud_bps"], color=ch_palette[: len(channel_fraud_df)], width=0.52)
    for bar, (_, row) in zip(bars2, channel_fraud_df.iterrows()):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            row["fraud_bps"] + 5.0,
            f"{row['fraud_bps']:.1f} bps\n({int(row['fraud_txns'])} txns)",
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=TEXT_MAIN,
        )
    ax2.set_title("Fraud Concentration by Transaction Channel", fontsize=11, fontweight="bold", pad=10)
    ax2.set_ylabel("Fraud Rate (Basis Points)")
    ax2.set_ylim(0, channel_fraud_df["fraud_bps"].max() * 1.28)
    ax2.grid(axis="y")

    # Panel 3 (Bottom Left): 30+ DPD Rate Heatmap (Income Segment x Utilization Band)
    ax3 = fig.add_subplot(gs[1, 0])
    pivot_df = cohort_df.pivot(
        index="income_segment",
        columns="utilization_band",
        values="dpd_30_plus_rate_pct",
    ).reindex(["Mass", "Affluent", "HNI"])
    sns.heatmap(
        pivot_df,
        annot=True,
        fmt=".1f",
        cmap="YlOrRd",
        linewidths=1.0,
        linecolor=BG_DARK,
        cbar_kws={"label": "30+ DPD Rate (%)"},
        ax=ax3,
        annot_kws={"fontsize": 10, "fontweight": "bold"},
    )
    ax3.set_title("30+ DPD Delinquency Rate (%) by Segment & Utilization", fontsize=11, fontweight="bold", pad=10)
    ax3.set_xlabel("Credit Utilization Band")
    ax3.set_ylabel("Income Segment")
    ax3.tick_params(axis="x", rotation=10)
    ax3.tick_params(axis="y", rotation=0)

    # Panel 4 (Bottom Right): Monthly Exposure at Risk Stacked by DPD Bucket
    ax4 = fig.add_subplot(gs[1, 1])
    months_short = [m[5:] for m in dpd_trend_df["month_key"]]
    ax4.stackplot(
        months_short,
        dpd_trend_df["dpd_30_m"],
        dpd_trend_df["dpd_60_m"],
        dpd_trend_df["dpd_90_m"],
        labels=["30+ DPD", "60+ DPD", "90+ DPD"],
        colors=[ACCENT_AMBER, "#FB7185", ACCENT_CORAL],
        alpha=0.88,
    )
    ax4.set_title("Monthly Delinquent Exposure at Risk by DPD Bucket (INR M)", fontsize=11, fontweight="bold", pad=10)
    ax4.set_xlabel("Month (2025)")
    ax4.set_ylabel("Delinquent Statement Balance (INR M)")
    ax4.legend(loc="upper left", frameon=True, facecolor=BG_DARK, edgecolor=GRID_COLOR, fontsize=9)
    ax4.grid(axis="y")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "risk_fraud_patterns.png"
    fig.savefig(out_path, bbox_inches="tight", facecolor=BG_DARK)
    plt.close(fig)

    return {
        "overall_fraud_bps": overall_fraud_bps,
        "velocity_events": velocity_events,
        "velocity_precision": round(velocity_precision, 1),
        "dec_exposure_m": dec_exposure_m,
        "top_mcc": f"{mcc_df.iloc[0]['mcc_category']} ({mcc_df.iloc[0]['fraud_bps']:.1f} bps)",
        "top_channel": f"{channel_fraud_df.iloc[0]['channel']} ({channel_fraud_df.iloc[0]['fraud_bps']:.1f} bps)",
        "out_path": out_path,
    }


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database missing at {DB_PATH}. Run build_warehouse.py first.")

    configure_style()

    with sqlite3.connect(DB_PATH) as conn:
        kpi_df = load_sql_df(conn, "02_kpi_executive.sql")
        velocity_df = load_sql_df(conn, "03_fraud_velocity.sql")
        cohort_df = load_sql_df(conn, "04_cohort_delinquency.sql")

        spend_stats = render_spend_dashboard(conn, kpi_df)
        risk_stats = render_risk_fraud_dashboard(conn, velocity_df, cohort_df)

    print("Generated Dashboards:")
    print(f"  1. {spend_stats['out_path']}")
    print(f"  2. {risk_stats['out_path']}")
    print("\nVerified Executive Summary (for README):")
    print(f"  Total Approved Spend  : INR {spend_stats['total_spend_m']:.2f}M")
    print(f"  Avg Monthly Active    : {spend_stats['avg_active_cards']:,} cards")
    print(f"  Average Ticket Size   : INR {spend_stats['overall_avg_ticket']:,.2f}")
    print(f"  Peak Spend Month      : {spend_stats['peak_month']}")
    print(f"  Overall Fraud Rate    : {risk_stats['overall_fraud_bps']:.1f} bps")
    print(f"  Highest Fraud MCC     : {risk_stats['top_mcc']}")
    print(f"  Highest Fraud Channel : {risk_stats['top_channel']}")
    print(f"  Velocity Bursts Found : {risk_stats['velocity_events']} ({risk_stats['velocity_precision']:.1f}% precision)")
    print(f"  Dec-2025 Risk Exposure: INR {risk_stats['dec_exposure_m']:.2f}M")


if __name__ == "__main__":
    main()