"""
Executa as consultas analiticas da Parte 2.1 sobre a camada Gold usando DuckDB.

DuckDB le os buckets (parquet ou csv) direto do disco, sem servidor e sem Java.

    pip install duckdb
    python -m analysis.run_analysis                 # roda todas, imprime e salva CSV
    python -m analysis.run_analysis q5              # roda so as queries que casam 'q5'

Saidas: analysis/resultados/<nome_query>.csv
"""
from __future__ import annotations
import os
import sys
import glob
import duckdb

from pipeline import config

SQL_DIR = os.path.join(config.ROOT, "sql", "analysis")
OUT_DIR = os.path.join(config.ROOT, "analysis", "resultados")

# tabelas Gold a registrar como views
GOLD_TABLES = [
    "dim_operadora", "dim_plano", "dim_corretor", "dim_empresa", "dim_beneficiario",
    "dim_data", "fato_vendas", "fato_utilizacao",
    "gold_sinistralidade_mensal_empresa", "gold_sinistralidade_empresa_12m",
]


def _register(con):
    """Cria uma view por tabela Gold, detectando parquet ou csv."""
    for t in GOLD_TABLES:
        parquet = os.path.join(config.GOLD_DIR, f"{t}.parquet")
        csv = os.path.join(config.GOLD_DIR, f"{t}.csv")
        # bucket Spark grava diretorio; bucket pandas grava arquivo unico
        if os.path.isdir(os.path.join(config.GOLD_DIR, t)):
            src = f"read_parquet('{os.path.join(config.GOLD_DIR, t)}/*.parquet')"
        elif os.path.exists(parquet):
            src = f"read_parquet('{parquet}')"
        elif os.path.exists(csv):
            src = f"read_csv_auto('{csv}')"
        else:
            continue
        con.execute(f"CREATE OR REPLACE VIEW {t} AS SELECT * FROM {src}")


def main(argv=None):
    argv = argv or sys.argv[1:]
    filtro = argv[0] if argv else ""
    os.makedirs(OUT_DIR, exist_ok=True)
    con = duckdb.connect()
    _register(con)

    arquivos = sorted(glob.glob(os.path.join(SQL_DIR, "*.sql")))
    for f in arquivos:
        nome = os.path.splitext(os.path.basename(f))[0]
        if filtro and filtro not in nome:
            continue
        with open(f, encoding="utf-8") as fh:
            sql = fh.read()
        df = con.execute(sql).df()
        print(f"\n{'='*80}\n{nome}\n{'='*80}")
        print(df.to_string(index=False))
        df.to_csv(os.path.join(OUT_DIR, f"{nome}.csv"), index=False)
    con.close()
    print(f"\nResultados salvos em {OUT_DIR}")


if __name__ == "__main__":
    main()
