import subprocess
import sys
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parent.parent
BANCO = RAIZ / "finlend.duckdb"
TABELA = "main.fct_transactions"


def rodar(*cmd):
    print("$", " ".join(cmd))
    if subprocess.run(cmd, cwd=RAIZ).returncode != 0:
        sys.exit(f"Falhou: {' '.join(cmd)}")


def sql(consulta):
    con = duckdb.connect(str(BANCO))
    try:
        return con.execute(consulta).fetchall()
    finally:
        con.close()


def main():
    py = sys.executable
    rodar(py, "scripts/carregar_lote.py", "1")
    rodar("dbt", "build", "--profiles-dir", ".", "--full-refresh")

    rodar(py, "scripts/carregar_lote.py", "2")
    rodar("dbt", "build", "--profiles-dir", ".")
    sql(f"create or replace table main.fct_transactions_incremental as select * from {TABELA}")

    rodar("dbt", "build", "--profiles-dir", ".", "--full-refresh")

    so_inc = sql(f"select count(*) from (select * from main.fct_transactions_incremental except select * from {TABELA})")[0][0]
    so_full = sql(f"select count(*) from (select * from {TABELA} except select * from main.fct_transactions_incremental)")[0][0]
    n_inc = sql("select count(*) from main.fct_transactions_incremental")[0][0]
    n_full = sql(f"select count(*) from {TABELA}")[0][0]

    print(f"\nlinhas incremental: {n_inc} | linhas full-refresh: {n_full}")
    print(f"so no incremental: {so_inc} | so no full-refresh: {so_full}")
    if so_inc == 0 and so_full == 0 and n_inc == n_full:
        print("OK: invariante valida (incremental == full-refresh)")
    else:
        sys.exit("FALHOU: incremental difere do full-refresh")


if __name__ == "__main__":
    main()
