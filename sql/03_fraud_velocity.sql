-- Fraud Velocity Detection: Rapid Multi-Swipe Bursts (<= 10 mins & >= INR 25K Rolling 3-Txn Spend)
WITH ordered_txns AS (
    SELECT
        t.txn_id,
        t.customer_id,
        d.full_date,
        t.txn_timestamp,
        t.amount,
        t.channel,
        t.is_fraud,
        t.declined_flag,
        m.mcc_category,
        m.risk_tier,
        LAG(t.txn_timestamp) OVER (
            PARTITION BY t.customer_id
            ORDER BY t.txn_timestamp, t.txn_id
        ) AS prev_txn_timestamp,
        SUM(t.amount) OVER (
            PARTITION BY t.customer_id
            ORDER BY t.txn_timestamp, t.txn_id
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_3_txn_spend
    FROM fact_transactions t
    JOIN dim_date d ON t.date_key = d.date_key
    JOIN dim_merchants m ON t.merchant_id = m.merchant_id
),
velocity_flags AS (
    SELECT
        *,
        ROUND(
            (julianday(txn_timestamp) - julianday(prev_txn_timestamp)) * 1440.0,
            2
        ) AS mins_since_prev_txn
    FROM ordered_txns
    WHERE prev_txn_timestamp IS NOT NULL
),
burst_summary AS (
    SELECT
        v.customer_id,
        c.card_tier,
        c.income_segment,
        v.full_date AS burst_date,
        COUNT(*) AS rapid_swipe_count,
        ROUND(SUM(v.amount), 2) AS burst_spend_inr,
        ROUND(MAX(v.rolling_3_txn_spend), 2) AS peak_3_txn_window_inr,
        ROUND(MIN(v.mins_since_prev_txn), 2) AS min_gap_minutes,
        SUM(v.is_fraud) AS confirmed_fraud_swipes,
        SUM(v.declined_flag) AS declined_swipes,
        GROUP_CONCAT(DISTINCT v.mcc_category) AS mccs_hit
    FROM velocity_flags v
    JOIN dim_customers c ON v.customer_id = c.customer_id
    WHERE v.mins_since_prev_txn <= 10.0
      AND v.rolling_3_txn_spend >= 25000.0
    GROUP BY v.customer_id, c.card_tier, c.income_segment, v.full_date
    HAVING COUNT(*) >= 2
)
SELECT
    DENSE_RANK() OVER (ORDER BY burst_spend_inr DESC) AS exposure_rank,
    customer_id,
    card_tier,
    income_segment,
    burst_date,
    rapid_swipe_count,
    burst_spend_inr,
    peak_3_txn_window_inr,
    min_gap_minutes,
    confirmed_fraud_swipes,
    declined_swipes,
    ROUND(100.0 * confirmed_fraud_swipes / rapid_swipe_count, 1) AS burst_fraud_precision_pct,
    mccs_hit
FROM burst_summary
ORDER BY exposure_rank, customer_id;