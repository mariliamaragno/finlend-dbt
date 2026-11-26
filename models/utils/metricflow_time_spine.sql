{{ config(materialized='table') }}

-- Grao: um dia. Exigido pelo MetricFlow para agregacoes por tempo.

select cast(range as date) as date_day
from range(date '2026-01-01', date '2027-12-31', interval 1 day)
