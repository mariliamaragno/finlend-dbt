-- [1] Staging nao deduplica: varias linhas por transaction_id.
-- Resultado no lote 1: X linhas para Y transacoes.
select
    count(*) as linhas,
    count(distinct transaction_id) as transacoes
from {{ ref('stg_transactions') }};


-- [2] Verificação de quais status chegam no mart
select status, count(*) as n, sum(revenue_impact) as receita from {{ ref('revenue_report') }} group by 1

-- [3] Verificação do status do mart x contra o último status real
with ultimo as (select transaction_id, status from {{ source('raw','transactions') }} qualify row_number() over (partition by transaction_id order by updated_at desc, _ingested_at desc) = 1) select u.status as status_real, r.status as status_no_mart, count(*) as n from {{ ref('revenue_report') }} r join ultimo u using (transaction_id) where r.status <> u.status group by 1, 2

-- [4] Taxa inflada sem deduplicação da stg_transaction
select (select sum(fee_amount) from {{ ref('revenue_report') }}) as taxa_no_mart, (select sum(fee_amount_cents)/100 from {{ source('raw','settlements') }}) as taxa_real

-- [5] Verificação de dias que ultrapassam fuso UTC x UTC -3
select count(*) as muda_de_dia from (select distinct transaction_id, created_at from {{ source('raw','transactions') }}) where cast(created_at as date) <> cast(timezone('America/Sao_Paulo', timezone('UTC', created_at)) as date)

--[6] Identificação de receita indevida
with ultimo as (select transaction_id, status from {{ source('raw','transactions') }} qualify row_number() over (partition by transaction_id order by updated_at desc, _ingested_at desc) = 1) select u.status as status_real, r.status as status_no_mart, count(*) as n, sum(amount_brl) as receita_indevida from {{ ref('revenue_report') }} r join ultimo u using (transaction_id) where r.status <> u.status and u.status in ('refunded', 'chargeback') group by 1, 2

