-- Grao: uma linha por repasse (settlement_id).
-- A taxa (fee_amount_cents) e do repasse inteiro, nao de cada transacao.

select
    settlement_id,
    merchant_id,
    transaction_ids,
    gross_amount_cents,
    fee_amount_cents,
    net_amount_cents,
    settlement_date,
    paid_at,
    paid_at is not null as is_paid,
    _ingested_at
from {{ source('raw', 'settlements') }}
