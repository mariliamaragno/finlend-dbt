{{ config(materialized='table') }}

-- Grao: uma linha por merchant_id (estado atual, sem historico de nome).

select merchant_id, trade_name, legal_name, mcc_code, updated_at
from {{ ref('stg_merchants') }}
