{{ config(materialized='table') }}

-- Grao: uma linha por transaction_id, com o status mais recente.
-- Datas de negocio em horario de Brasilia. Taxas ficam em fct_settlements.

with transacoes as (
    select * from {{ ref('stg_transactions') }}
),

repasses as (
    select transaction_id, settlement_id, settlement_date
    from {{ ref('int_settlement_transactions') }}
)

select
    t.transaction_id,
    t.merchant_id,
    t.customer_id,
    t.payment_method,
    t.status,
    t.created_at,
    t.created_at_brt,
    t.created_date_brt,
    t.updated_at_brt as status_updated_at_brt,
    cast(t.updated_at_brt as date) as status_updated_date_brt,
    t.amount_cents,
    case when t.status in ('captured', 'refunded', 'chargeback') then t.amount_cents else 0 end as tpv_cents,
    case when t.status = 'captured' then t.amount_cents else 0 end as net_tpv_cents,
    t.status in ('captured', 'refunded', 'chargeback') as is_captured,
    t.status = 'refunded' as is_refunded,
    t.status = 'chargeback' as is_chargeback,
    r.settlement_id,
    r.settlement_date,
    t._ingested_at
from transacoes t
left join repasses r using (transaction_id)
