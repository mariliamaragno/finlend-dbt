{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key='transaction_id'
    )
}}

-- Grao: uma linha por transaction_id, com o status mais recente.
-- Datas de negocio em horario de Brasilia. Taxas ficam em fct_settlements.
--
-- Incremental: recalcula so as transacoes afetadas desde a ultima carga
-- (linha nova em raw.transactions ou repasse novo), com janela de 3 dias.
-- O recalculo usa o historico completo de cada transacao afetada.

{% set janela_dias = 3 %}

with

{% if is_incremental() %}
marca_dagua as (
    select max(_ingested_at) - interval '{{ janela_dias }} days' as desde
    from {{ this }}
),

afetadas as (
    select transaction_id
    from {{ source('raw', 'transactions') }}
    where _ingested_at > (select desde from marca_dagua)

    union

    select unnest(transaction_ids) as transaction_id
    from {{ source('raw', 'settlements') }}
    where _ingested_at > (select desde from marca_dagua)
),
{% endif %}

transacoes as (
    select * from {{ ref('stg_transactions') }}
    {% if is_incremental() %}
    where transaction_id in (select transaction_id from afetadas)
    {% endif %}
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
