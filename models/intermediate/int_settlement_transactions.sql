-- Grao: uma linha por par (repasse, transacao).
-- Abre o array transaction_ids uma unica vez, para os joins seguintes serem por igualdade.

select
    s.settlement_id,
    s.merchant_id,
    s.settlement_date,
    unnest(s.transaction_ids) as transaction_id
from {{ ref('stg_settlements') }} s
