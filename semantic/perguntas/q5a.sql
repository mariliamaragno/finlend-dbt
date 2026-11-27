-- SQL gerado pelo MetricFlow (mf query --explain)

SELECT
  DATE_TRUNC('quarter', created_date_brt) AS metric_time__quarter
  , COUNT(DISTINCT customer_id) AS unique_customers
FROM "finlend"."main"."fct_transactions" transactions_src_10000
WHERE DATE_TRUNC('day', created_date_brt) BETWEEN '2026-10-01' AND '2026-12-31'
GROUP BY
  DATE_TRUNC('quarter', created_date_brt)
