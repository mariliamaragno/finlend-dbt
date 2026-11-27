⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.07 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

WITH cm_5_cte AS (
  SELECT
    merchant
    , SUM(__chargebacks) AS chargebacks
    , SUM(__captured_transactions) AS captured_transactions
  FROM (
    SELECT
      merchant_id AS merchant
      , case when is_chargeback then 1 else 0 end AS __chargebacks
      , case when is_captured then 1 else 0 end AS __captured_transactions
    FROM "finlend"."main"."fct_transactions" transactions_src_10000
    WHERE DATE_TRUNC('day', created_date_brt) BETWEEN '2026-10-01' AND '2026-11-20'
  ) subq_6
  GROUP BY
    merchant
)

SELECT
  COALESCE(subq_9.merchant, subq_10.merchant) AS merchant
  , MAX(subq_9.chargeback_rate) AS chargeback_rate
  , MAX(subq_10.chargebacks) AS chargebacks
  , MAX(subq_10.captured_transactions) AS captured_transactions
FROM (
  SELECT
    merchant
    , CAST(chargebacks AS DOUBLE) / CAST(NULLIF(captured_transactions, 0) AS DOUBLE) AS chargeback_rate
  FROM cm_5_cte
) subq_9
FULL OUTER JOIN (
  SELECT
    merchant
    , chargebacks
    , captured_transactions
  FROM cm_5_cte
) subq_10
ON
  subq_9.merchant = subq_10.merchant
GROUP BY
  COALESCE(subq_9.merchant, subq_10.merchant)
ORDER BY chargeback_rate DESC
