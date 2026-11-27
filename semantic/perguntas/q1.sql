⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.07 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  metric_time__month
  , SUM(tpv) AS tpv
  , SUM(captured_transactions) AS captured_transactions
FROM (
  SELECT
    DATE_TRUNC('month', created_date_brt) AS metric_time__month
    , merchant_id AS merchant
    , payment_method AS transaction__payment_method
    , tpv_cents / 100.0 AS tpv
    , case when is_captured then 1 else 0 end AS captured_transactions
  FROM "finlend"."main"."fct_transactions" transactions_src_10000
  WHERE DATE_TRUNC('day', created_date_brt) BETWEEN '2026-10-01' AND '2026-10-31'
) subq_5
WHERE (transaction__payment_method = 'pix') AND (merchant = 'M001')
GROUP BY
  metric_time__month
