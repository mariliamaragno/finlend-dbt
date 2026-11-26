-- [1] Staging nao deduplica: varias linhas por transaction_id.
-- Resultado no lote 1: 15.855 linhas para 7.743 transacoes.
select
    count(*) as linhas,
    count(distinct transaction_id) as transacoes
from {{ ref('stg_transactions') }};


-- [2] Verificação de quais status chegam no mart
-- Resultado: só captured 6.973 transações
select status, count(*) as n, sum(revenue_impact) as receita from {{ ref('revenue_report') }} group by 1;

-- [3] Verificação do status do mart x contra o último status real
-- Resultado: 356 refunded e 85 chargeback aparecem como captured
with ultimo as (select transaction_id, status from {{ source('raw','transactions') }} qualify row_number() over (partition by transaction_id order by updated_at desc, _ingested_at desc) = 1) select u.status as status_real, r.status as status_no_mart, count(*) as n from {{ ref('revenue_report') }} r join ultimo u using (transaction_id) where r.status <> u.status group by 1, 2;

-- [4] Taxa inflada - fan-out do repasse (a taxa do repasse inteiro se repete em cada transação)
-- Resultado: R$29.543,43 no mart contra R$10.069,83 reais (2,9 vezes)
select (select sum(fee_amount) from {{ ref('revenue_report') }}) as taxa_no_mart, (select sum(fee_amount_cents)/100 from {{ source('raw','settlements') }}) as taxa_real;

-- [5] Verificação de dias que ultrapassam fuso UTC x UTC -3
-- Resultado: 1.657 transações
select count(*) as muda_de_dia from (select distinct transaction_id, created_at from {{ source('raw','transactions') }}) where cast(created_at as date) <> cast(timezone('America/Sao_Paulo', timezone('UTC', created_at)) as date);

--[6] Identificação de receita indevida
-- Resultado: R$32.746,11 (refunded) + R$8.129,31 (chargeback) = R$49.875,42
with ultimo as (select transaction_id, status from {{ source('raw','transactions') }} qualify row_number() over (partition by transaction_id order by updated_at desc, _ingested_at desc) = 1) select u.status as status_real, r.status as status_no_mart, count(*) as n, sum(amount_brl) as receita_indevida from {{ ref('revenue_report') }} r join ultimo u using (transaction_id) where r.status <> u.status and u.status in ('refunded', 'chargeback') group by 1, 2;

