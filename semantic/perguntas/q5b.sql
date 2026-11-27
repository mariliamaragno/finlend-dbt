⠋ Initiating query…⠙ Initiating query…✔ Success 🦄 - query completed after 0.07 seconds
🔎 SQL (remove --explain to see data or add --show-dataflow-plan to see the generated dataflow plan):

SELECT
  merchant_id AS merchant
  , COUNT(DISTINCT customer_id) AS unique_customers
FROM "finlend"."main"."fct_transactions" transactions_src_10000
WHERE DATE_TRUNC('day', created_date_brt) BETWEEN '2026-10-01' AND '2026-11-20'
GROUP BY
  merchant_id
ORDER BY unique_customers DESC
