-- Grao: uma linha por merchant (estado atual; raw.merchants e sobrescrita a cada carga).

select
    id as merchant_id,
    trade_name,
    legal_name,
    mcc_code,
    updated_at
from {{ source('raw', 'merchants') }}
