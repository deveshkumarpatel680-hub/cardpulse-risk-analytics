-- Credit Risk Segmentation: Utilization Bands vs. DPD Delinquency & Portfolio Exposure Share
WITH billing_enriched AS (
    SELECT
        b.billing_id,
        b.customer_id,
        b.month_key,
        c.income_segment,
        c.card_tier,
        c.credit_limit,
        b.statement_balance,
        b.payment_made,
        b.utilization_pct,
        b.dpd_bucket,
        CASE
            WHEN b.utilization_pct < 30.0 THEN '1. Low (<30%)'
            WHEN b.utilization_pct <= 70.0 THEN '2. Moderate (30-70%)'
            ELSE '3. High (>70%)'
        END AS utilization_band
    FROM fact_monthly_billing b
    JOIN dim_customers c ON b.customer_id = c.customer_id
),
segment_agg AS (
    SELECT
        income_segment,
        utilization_band,
        COUNT(*) AS account_months,
        COUNT(DISTINCT customer_id) AS unique_customers,
        ROUND(AVG(utilization_pct), 2) AS avg_utilization_pct,
        ROUND(SUM(statement_balance) / 1e6, 2) AS total_balance_m,
        SUM(CASE WHEN dpd_bucket != 'Current' THEN 1 ELSE 0 END) AS dpd_30_plus_cnt,
        SUM(CASE WHEN dpd_bucket IN ('60+ DPD', '90+ DPD') THEN 1 ELSE 0 END) AS dpd_60_plus_cnt,
        SUM(CASE WHEN dpd_bucket = '90+ DPD' THEN 1 ELSE 0 END) AS dpd_90_plus_cnt,
        ROUND(
            SUM(CASE WHEN dpd_bucket != 'Current' THEN statement_balance ELSE 0 END) / 1e6,
            2
        ) AS exposure_at_risk_m
    FROM billing_enriched
    GROUP BY income_segment, utilization_band
)
SELECT
    RANK() OVER (ORDER BY exposure_at_risk_m DESC) AS risk_rank,
    income_segment,
    utilization_band,
    account_months,
    unique_customers,
    avg_utilization_pct,
    total_balance_m,
    ROUND(100.0 * dpd_30_plus_cnt / NULLIF(account_months, 0), 2) AS dpd_30_plus_rate_pct,
    ROUND(100.0 * dpd_60_plus_cnt / NULLIF(account_months, 0), 2) AS dpd_60_plus_rate_pct,
    ROUND(100.0 * dpd_90_plus_cnt / NULLIF(account_months, 0), 2) AS dpd_90_plus_rate_pct,
    exposure_at_risk_m,
    ROUND(
        100.0 * exposure_at_risk_m / NULLIF(SUM(exposure_at_risk_m) OVER (), 0),
        2
    ) AS portfolio_risk_share_pct
FROM segment_agg
ORDER BY income_segment, utilization_band;