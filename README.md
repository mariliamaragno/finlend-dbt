# finlend-dbt

Projeto do teste técnico (Analytics Engineer). O repositório original não foi
recebido, então o projeto legado foi recriado a partir do enunciado e os dados
são sintéticos (ver `scripts/gerar_dados.py`, com seed fixa).

## Como rodar (Windows / PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python scripts/gerar_dados.py      # gera data/lote_1 e data/lote_2
python scripts/carregar_lote.py 1  # carrega o lote 1 no schema raw (finlend.duckdb)
dbt build --profiles-dir .
```

Para a Parte 4: `python scripts/carregar_lote.py 2` e rodar o dbt de novo.
Para recomeçar do zero, basta carregar o lote 1 de novo.

## Legado: adaptações de dialeto (BigQuery -> DuckDB)

O código legado foi copiado do enunciado sem corrigir a lógica. Só três
trechos de sintaxe do BigQuery foram adaptados para rodar no DuckDB, com
comentário no próprio arquivo:

- `CURRENT_TIMESTAMP()` -> `CURRENT_TIMESTAMP`
- `t.transaction_id IN UNNEST(s.transaction_ids)` -> `list_contains(s.transaction_ids, t.transaction_id)`
- `partition_by` do `revenue_report` comentado (formato só do BigQuery)

## Dados sintéticos

| | Lote 1 | Lote 2 |
| --- | --- | --- |
| Linhas de transação | 16.110 (7.998 transações, jun–nov/2026) | 651 (350 transações) |
| Merchants | 20 | 20 (3 com `trade_name` alterado) |
| Repasses | 2.929 | 94 |

As armadilhas injetadas de propósito estão listadas no topo de `scripts/gerar_dados.py`.
