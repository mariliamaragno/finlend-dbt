-- Regra de negocio: o bruto de cada repasse = soma das transacoes que ele cobre.
-- Repasses com transacoes que ainda nao chegaram ficam de fora
-- (cobertos pelo teste de relationships com severidade warn).

with soma_transacoes as (
    select
        st.settlement_id,
        sum(t.amount_cents) as soma_amount_cents,
        count(t.transaction_id) as n_encontradas,
        count(*) as n_no_repasse
    from {{ ref('int_settlement_transactions') }} st
    left join {{ ref('fct_transactions') }} t using (transaction_id)
    group by 1
)

select s.settlement_id, s.gross_amount_cents, st.soma_amount_cents
from {{ ref('fct_settlements') }} s
join soma_transacoes st using (settlement_id)
where st.n_encontradas = st.n_no_repasse
  and s.gross_amount_cents <> st.soma_amount_cents
