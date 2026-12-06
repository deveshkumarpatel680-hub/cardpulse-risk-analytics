-- Executive Monthly KPIs: Spend Volume, Active Cards, Fraud BPS, MoM Growth & 3M Rolling Trend
WITH monthly_base AS (
    SELECT
        SUBSTR(d.full_date, 1, 7) AS month_key,
        d.month AS month_num,
        d.month_name,
        COUNT(DISTINCT t.customer_id) AS active_cards,
        COUNT(*) AS total_txns,
        SUM(CASE WHEN t.declined_flag = 0 THEN 1 ELSE 0 END) AS approved_txns,
        SUM(CASE WHEN t.declined_flag = 1 THEN 1 ELSE 0 END) AS declined_txns,
        SUM(t.is_fraud) AS fraud_txns,
        SUM(CASE WHEN t.declined_flag = 0 THEN t.amount ELSE 0 END) AS approved_spend,
        SUM(CASE WHEN t.is_fraud = 1 AND t.declined_flag = 0 THEN t.amount ELSE 0 END) AS net_fraud_loss
    FROM fact_transactions t
    JOIN dim_date d ON t.date_key = d.date_key
    GROUP BY SUBSTR(d.full_date, 1, 7), d.month, d.month_name
),
monthly_windowed AS (
    SELECT
        month_key,
        month_num,
        month_name,
        active_cards,
        total_txns,
        approved_txns,
        ROUND(100.0 * declined_txns / NULLIF(total_txns, 0), 2) AS decline_rate_pct,
        approved_spend,
        ROUND(approved_spend / 1e6, 2) AS approved_spend_m,
        ROUND(approved_spend / NULLIF(approved_txns, 0), 2) AS avg_ticket_size,
        fraud_txns,
        ROUND(10000.0 * fraud_txns / NULLIF(total_txns, 0), 1) AS fraud_rate_bps,
        ROUND(net_fraud_loss / 1e6, 3) AS net_fraud_loss_m,
        LAG(approved_spend) OVER (ORDER BY month_num) AS prev_month_spend,
        AVG(approved_spend) OVER (
            ORDER BY month_num
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_3m_spend,
        RANK() OVER (ORDER BY approved_spend DESC) AS spend_rank
    FROM monthly_base
)
SELECT
    month_key,
    month_name,
    active_cards,
    total_txns,
    approved_txns,
    decline_rate_pct,
    approved_spend_m,
    avg_ticket_size,
    fraud_txns,
    fraud_rate_bps,
    net_fraud_loss_m,
    ROUND(
        100.0 * (approved_spend - prev_month_spend) / NULLIF(prev_month_spend, 0),
        2
    ) AS mom_spend_growth_pct,
    ROUND(rolling_3m_spend / 1e6, 2) AS rolling_3m_spend_m,
    spend_rank
FROM monthly_windowed
ORDER BY month_num;