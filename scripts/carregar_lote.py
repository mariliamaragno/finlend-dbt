"""
Carrega um lote no schema raw do DuckDB (finlend.duckdb, na raiz do projeto).

Uso:
  python scripts/carregar_lote.py 1   # recria o raw do zero com o lote 1
  python scripts/carregar_lote.py 2   # append do lote 2 (precisa do lote 1 antes)

Regras (do enunciado):
  - raw.transactions e raw.settlements: append
  - raw.merchants: sobrescrita a cada carga, sem historico
"""

import sys
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "finlend.duckdb"


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("1", "2"):
        sys.exit("Uso: python scripts/carregar_lote.py 1|2")
    lote = int(sys.argv[1])
    pasta = RAIZ / "data" / f"lote_{lote}"
    arq = {t: (pasta / f"{t}.parquet").as_posix() for t in ("transactions", "merchants", "settlements")}
    for caminho in arq.values():
        if not Path(caminho).exists():
            sys.exit(f"Arquivo nao encontrado: {caminho}. Rode antes: python scripts/gerar_dados.py")

    con = duckdb.connect(str(BANCO))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    con.execute("CREATE TABLE IF NOT EXISTS raw._cargas (lote INTEGER, carregado_em TIMESTAMP)")
    ja_carregados = {r[0] for r in con.execute("SELECT lote FROM raw._cargas").fetchall()}

    if lote == 1:
        con.execute(f"CREATE OR REPLACE TABLE raw.transactions AS SELECT * FROM read_parquet('{arq['transactions']}')")
        con.execute(f"CREATE OR REPLACE TABLE raw.settlements AS SELECT * FROM read_parquet('{arq['settlements']}')")
        con.execute("DELETE FROM raw._cargas")
    else:
        if 1 not in ja_carregados:
            sys.exit("Carregue o lote 1 antes do lote 2.")
        if 2 in ja_carregados:
            sys.exit("O lote 2 ja foi carregado. Para recomecar, rode o lote 1 de novo.")
        con.execute(f"INSERT INTO raw.transactions SELECT * FROM read_parquet('{arq['transactions']}')")
        con.execute(f"INSERT INTO raw.settlements SELECT * FROM read_parquet('{arq['settlements']}')")

    con.execute(f"CREATE OR REPLACE TABLE raw.merchants AS SELECT * FROM read_parquet('{arq['merchants']}')")
    con.execute("INSERT INTO raw._cargas VALUES (?, now())", [lote])

    for tabela in ("transactions", "merchants", "settlements"):
        n = con.execute(f"SELECT count(*) FROM raw.{tabela}").fetchone()[0]
        print(f"raw.{tabela}: {n} linhas")
    con.close()


if __name__ == "__main__":
    main()
