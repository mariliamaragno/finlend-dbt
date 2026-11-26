-- Grao: uma linha por transaction_id, na versao mais recente (ultimo status).
-- raw.transactions e append-only: cada mudanca de status chega como uma linha nova.

with versoes as (
    select
        *,
        row_number() over (
            partition by transaction_id
            order by updated_at desc, _ingested_at desc
        ) as ordem_versao
    from {{ source('raw', 'transactions') }}
),

ultima_versao as (
    select * from versoes
    where ordem_versao = 1
)

select
    transaction_id,
    merchant_id,
    customer_id,
    amount_cents,
    cast(amount_cents as decimal(18, 2)) / 100 as amount_brl,
    status,
    payment_method,
    created_at,
    timezone('America/Sao_Paulo', timezone('UTC', created_at)) as created_at_brt,
    cast(timezone('America/Sao_Paulo', timezone('UTC', created_at)) as date) as created_date_brt,
    updated_at,
    timezone('America/Sao_Paulo', timezone('UTC', updated_at)) as updated_at_brt,
    _ingested_at
from ultima_versao
where status != 'test'
