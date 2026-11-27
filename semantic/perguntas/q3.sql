-- SQL gerado pelo MetricFlow (mf query --explain)

SELECT
  metric_time__week
  , SUM(__fee_revenue) AS fee_revenue
FROM (
  SELECT
    DATE_TRUNC('week', settlement_date) AS metric_time__week
    , fee_amount_cents / 100.0 AS __fee_revenue
  FROM "finlend"."main"."fct_settlements" settlements_src_10000
  WHERE DATE_TRUNC('day', settlement_date) BETWEEN '2026-11-09' AND '2026-11-15'
) subq_5
GROUP BY
  metric_time__week
