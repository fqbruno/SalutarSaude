"""
Validacao dos buckets materializados — SEM Spark/Java (usa pandas).

Roda depois de `python -m pipeline.run_pipeline`.
Le os buckets em datalake/{silver,gold} e _quarentena, aceita CSV ou parquet,
e confere os numeros-alvo. Falha (exit 1) se algo destoar.

    python -m tests.validate_buckets
"""
from __future__ import annotations
import os
import sys
import glob
import pandas as pd

from pipeline import config

ESPERADO = {
    "silver.contratos": 108,
    "silver.utilizacao": 6109,
    "quarentena.utilizacao": 356,
    "gold.fato_vendas": 108,
    "gold.fato_utilizacao": 6109,
    "gold.dim_empresa": 40,
    "gold.dim_beneficiario": 1558,
    "soma_num_vidas": 42904,
    "sinistralidade": 0.4824,
    "sinistralidade_tol": 0.02,
    "imputados": 1,
}


def _load(camada_dir, nome):
    """Le o bucket independente do formato (parquet ou csv), com fallback."""
    erros = []
    for ext, reader in ((".parquet", pd.read_parquet), (".csv", pd.read_csv)):
        p = os.path.join(camada_dir, nome + ext)
        if os.path.exists(p):
            try:
                return reader(p)
            except Exception as e:
                erros.append(f"{ext}: {e}")
    raise FileNotFoundError(f"bucket {camada_dir}/{nome}: {'; '.join(erros) or 'inexistente'}")


def main():
    checks = []
    def ck(nome, cond, det=""):
        checks.append((nome, bool(cond), det))

    con = _load(config.SILVER_DIR, "contratos")
    ck("silver.contratos==108", len(con) == ESPERADO["silver.contratos"], len(con))
    uti = _load(config.SILVER_DIR, "utilizacao")
    ck("silver.utilizacao==6109", len(uti) == ESPERADO["silver.utilizacao"], len(uti))
    quar = _load(config.QUARANTINE_DIR, "utilizacao")
    ck("quarentena.utilizacao==356", len(quar) == ESPERADO["quarentena.utilizacao"], len(quar))

    fv = _load(config.GOLD_DIR, "fato_vendas")
    ck("gold.fato_vendas==108", len(fv) == ESPERADO["gold.fato_vendas"], len(fv))
    ck("soma_num_vidas==42904", int(fv["num_vidas"].sum()) == ESPERADO["soma_num_vidas"], int(fv["num_vidas"].sum()))
    ck("imputados==1", int(fv["flag_valor_imputado"].sum()) == ESPERADO["imputados"], int(fv["flag_valor_imputado"].sum()))

    fu = _load(config.GOLD_DIR, "fato_utilizacao")
    ck("gold.fato_utilizacao==6109", len(fu) == ESPERADO["gold.fato_utilizacao"], len(fu))
    demp = _load(config.GOLD_DIR, "dim_empresa")
    ck("gold.dim_empresa==40", demp["empresa_id"].nunique() == ESPERADO["gold.dim_empresa"], demp["empresa_id"].nunique())
    dben = _load(config.GOLD_DIR, "dim_beneficiario")
    ck("gold.dim_beneficiario==1558", len(dben) == ESPERADO["gold.dim_beneficiario"], len(dben))

    mensal = _load(config.GOLD_DIR, "gold_sinistralidade_mensal_empresa")
    dup = int(mensal.duplicated(["empresa_id", "ano_mes"]).sum())
    ck("sem duplicata empresa-mes", dup == 0, dup)
    ratio = mensal["sinistro_mes"].sum() / mensal["receita_mes"].sum()
    ck("sinistralidade~0.48", abs(ratio - ESPERADO["sinistralidade"]) < ESPERADO["sinistralidade_tol"], round(ratio, 4))

    print("\n=== VALIDACAO DOS BUCKETS (pandas, sem Java) ===")
    ok = True
    for nome, cond, det in checks:
        print(f"  [{'OK ' if cond else 'FAIL'}] {nome}  ({det})")
        ok = ok and cond
    print("\nRESULTADO:", "APROVADO" if ok else "REPROVADO")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
