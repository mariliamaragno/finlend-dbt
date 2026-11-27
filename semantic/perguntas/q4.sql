⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.06 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  metric_time__day
  , SUM(__refunded_transactions) AS refunded_transactions
FROM (
  SELECT
    DATE_TRUNC('day', status_updated_date_brt) AS metric_time__day
    , case when is_refunded then 1 else 0 end AS __refunded_transactions
  FROM "finlend"."main"."fct_transactions" transactions_src_10000
  WHERE DATE_TRUNC('day', status_updated_date_brt) BETWEEN '2026-11-20' AND '2026-11-20'
) subq_5
GROUP BY
  metric_time__day
