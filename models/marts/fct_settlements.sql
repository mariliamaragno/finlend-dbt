{{ config(materialized='table') }}

-- Grao: uma linha por repasse. E aqui que vive a receita da FinLend (fee_amount_cents).

select
    settlement_id,
    merchant_id,
    settlement_date,
    paid_at,
    is_paid,
    gross_amount_cents,
    fee_amount_cents,
    net_amount_cents,
    len(transaction_ids) as n_transactions,
    _ingested_at
from {{ ref('stg_settlements') }}
