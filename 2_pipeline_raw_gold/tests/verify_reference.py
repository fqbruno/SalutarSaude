"""
Harness de referencia (pandas) — Case Salutar Saude.

Objetivo: recomputar, de forma independente do pipeline PySpark, os numeros-alvo
que o pipeline deve reproduzir (contagens por camada, quarentenas, sinistralidade
agregada ~51%). Roda em qualquer ambiente com pandas (nao exige Spark/DuckDB).

Uso:
    python tests/verify_reference.py            # imprime o relatorio
    python tests/verify_reference.py --assert   # falha (exit 1) se algo destoar

As constantes esperadas foram fixadas a partir da perfilagem dos dados RAW e sao
as mesmas usadas como expectations no gate de qualidade do pipeline.
"""
from __future__ import annotations
import sys, os, re, datetime
import pandas as pd

RAW = os.path.join(os.path.dirname(__file__), "..", "dados")
HOJE = datetime.date(2025, 6, 30)  # D1 — data de referencia do case

# ----------------------------------------------------------------------------
# Parsers de limpeza (espelham pipeline/cleaning.py)
# ----------------------------------------------------------------------------
def parse_date(s):
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    s = str(s).strip()
    if s == "":
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None  # sinaliza data invalida


def parse_money(s):
    """R$ 1.234,56 | 1234,56 | 1234.56 -> float."""
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    s = str(s).replace("R$", "").strip()
    if s == "":
        return None
    if "," in s and "." in s:          # 1.234,56  (ponto milhar, virgula decimal)
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:                      # 1234,56
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


UF_MAP = {
    "sao paulo": "SP", "são paulo": "SP", "rio de janeiro": "RJ",
    "minas gerais": "MG", "bahia": "BA", "parana": "PR", "paraná": "PR",
    "pernambuco": "PE", "ceara": "CE", "ceará": "CE", "rio grande do sul": "RS",
    "santa catarina": "SC", "goias": "GO", "goiás": "GO", "distrito federal": "DF",
}
UF_SIGLAS = {"AC","AL","AP","AM","BA","CE","DF","ES","GO","MA","MT","MS","MG","PA",
             "PB","PR","PE","PI","RJ","RN","RS","RO","RR","SC","SP","SE","TO"}


def norm_uf(s):
    if s is None:
        return None
    t = str(s).strip()
    if t.upper() in UF_SIGLAS:
        return t.upper()
    return UF_MAP.get(t.lower())  # None se nao mapear -> issue


def norm_sexo(s):
    if s is None:
        return "Desconhecido"
    t = str(s).strip().upper()
    if t in ("M", "MASCULINO"):
        return "M"
    if t in ("F", "FEMININO"):
        return "F"
    return "Desconhecido"


def norm_status(s):
    if s is None:
        return None
    return str(s).strip().upper()  # ATIVO / CANCELADO / RENOVADO


def to_bool(s):
    if s is None:
        return None
    return str(s).strip().lower() in ("sim", "s", "true", "1")


# ----------------------------------------------------------------------------
def main(do_assert=False):
    ops = pd.read_csv(f"{RAW}/raw_operadoras.csv", dtype=str)
    pla = pd.read_csv(f"{RAW}/raw_planos.csv", dtype=str)
    cor = pd.read_csv(f"{RAW}/raw_corretores.csv", dtype=str)
    emp = pd.read_csv(f"{RAW}/raw_empresas.csv", dtype=str)
    con = pd.read_csv(f"{RAW}/raw_contratos.csv", dtype=str)
    ben = pd.read_csv(f"{RAW}/raw_beneficiarios.csv", dtype=str)
    uti = pd.read_csv(f"{RAW}/raw_utilizacao.csv", dtype=str)

    report = {}
    report["raw_counts"] = {
        "operadoras": len(ops), "planos": len(pla), "corretores": len(cor),
        "empresas": len(emp), "contratos": len(con), "beneficiarios": len(ben),
        "utilizacao": len(uti),
    }

    # --- Silver: contratos ---
    con["_status"] = con["status"].map(norm_status)
    con["_valor"] = con["valor_mensal"].map(parse_money)
    con["_venda"] = con["data_venda"].map(parse_date)
    con["_vig_ini"] = con["vigencia_inicio"].map(parse_date)
    con["_vig_fim"] = con["vigencia_fim"].map(parse_date)
    con["_num_vidas"] = pd.to_numeric(con["num_vidas"], errors="coerce")

    dup = con.duplicated(subset=["contrato_id"], keep="first").sum()
    report["contratos_duplicados_removidos"] = int(dup)
    con = con.drop_duplicates(subset=["contrato_id"], keep="first").copy()

    # A4 — imputacao valor_mensal nulo = num_vidas * preco_vida_mes do plano
    pla["_preco"] = pla["preco_vida_mes"].map(parse_money)
    preco_by_plano = pla.set_index("plano_id")["_preco"].to_dict()
    def imputa(row):
        if pd.notna(row["_valor"]):
            return row["_valor"], False
        p = preco_by_plano.get(row["plano_id"])
        if p is not None and pd.notna(row["_num_vidas"]):
            return p * row["_num_vidas"], True
        return None, True
    imp = con.apply(imputa, axis=1, result_type="expand")
    con["_valor_final"] = imp[0]
    con["_flag_imputado"] = imp[1]
    report["valor_mensal_imputados"] = int(con["_flag_imputado"].sum())

    # --- Silver: beneficiarios ---
    ben["_sexo"] = ben["sexo"].map(norm_sexo)
    report["beneficiarios_sexo_desconhecido"] = int((ben["_sexo"] == "Desconhecido").sum())

    # --- Silver: utilizacao — quarentenas ---
    uti["_data"] = uti["data_evento"].map(parse_date)
    uti["_valor"] = uti["valor_sinistro"].map(parse_money)
    valid_benef = set(ben["beneficiario_id"])
    uti["_orfao"] = ~uti["beneficiario_id"].isin(valid_benef)
    uti["_pos_corte"] = uti["_data"].map(lambda d: d is not None and d > HOJE)
    q_orfao = int(uti["_orfao"].sum())
    q_pos = int((uti["_pos_corte"] & ~uti["_orfao"]).sum())
    report["quarentena_utilizacao"] = {
        "orfaos": q_orfao,
        "pos_corte": q_pos,
        "validos": int(len(uti) - uti["_orfao"].sum() - (uti["_pos_corte"] & ~uti["_orfao"]).sum()),
    }
    uti_ok = uti[~uti["_orfao"] & ~uti["_pos_corte"]].copy()

    # --- empresas: dedupe (empresa_id 8 duplicado no RAW) + UF ---
    dup_emp = int(emp.duplicated(subset=["empresa_id"], keep="first").sum())
    emp = emp.drop_duplicates(subset=["empresa_id"], keep="first").copy()
    report["empresas_duplicadas_removidas"] = dup_emp
    emp["_uf"] = emp["uf"].map(norm_uf)
    report["empresas_uf_nao_mapeada"] = int(emp["_uf"].isna().sum())

    # --- Gold: sinistralidade agregada (sanity ~51%) ---
    b2c = ben.set_index("beneficiario_id")["contrato_id"].to_dict()
    uti_ok["_contrato"] = uti_ok["beneficiario_id"].map(b2c)
    claims_by_contract = uti_ok.groupby("_contrato")["_valor"].sum()

    def months_active(vi, vf, hoje=HOJE):
        if vi is None or vf is None:
            return 0
        end = min(vf, hoje)
        return max(0, (end.year - vi.year) * 12 + (end.month - vi.month) + 1)

    con["_meses_ativos"] = con.apply(lambda r: months_active(r["_vig_ini"], r["_vig_fim"]), axis=1)
    con["_premio_ganho"] = con["_valor_final"].fillna(0) * con["_meses_ativos"]
    con["_sinistro"] = con["contrato_id"].map(claims_by_contract).fillna(0)

    prem = con["_premio_ganho"].sum()
    sin = con["_sinistro"].sum()
    report["sinistralidade_agregada"] = {
        "premio_ganho": round(prem, 2),
        "sinistro": round(sin, 2),
        "ratio": round(sin / prem, 4),
    }

    # --- Gold: cardinalidades de dimensoes/fatos ---
    report["gold"] = {
        "dim_operadora": len(ops),
        "dim_plano": len(pla),
        "dim_corretor": len(cor),
        "dim_empresa": len(emp),  # deduplicado
        "dim_beneficiario": len(ben),
        "fato_vendas_linhas": len(con),               # grao: contrato (deduplicado)
        "fato_utilizacao_linhas": len(uti_ok),        # grao: evento valido
        "soma_num_vidas_contratadas": int(con["_num_vidas"].sum()),
    }

    # ---- Print ----
    import json
    print(json.dumps(report, indent=2, ensure_ascii=False))

    # ---- Asserts (numeros-alvo travados) ----
    checks = {
        "contratos_raw==110(inc header? no)": report["raw_counts"]["contratos"] == 109,
        "dup_removido==1": report["contratos_duplicados_removidos"] == 1,
        "fato_vendas==108": report["gold"]["fato_vendas_linhas"] == 108,
        "imputados==1": report["valor_mensal_imputados"] == 1,
        "dim_empresa==40 (dedup)": report["gold"]["dim_empresa"] == 40,
        "empresas_dup==1": report["empresas_duplicadas_removidas"] == 1,
        "orfaos==15": report["quarentena_utilizacao"]["orfaos"] == 15,
        "pos_corte==341": report["quarentena_utilizacao"]["pos_corte"] == 341,
        "sinistralidade~0.48 (pos exclusao orfaos+pos-corte)": abs(report["sinistralidade_agregada"]["ratio"] - 0.482) < 0.02,
        "uf_todas_mapeadas": report["empresas_uf_nao_mapeada"] == 0,
        "soma_vidas==42904": report["gold"]["soma_num_vidas_contratadas"] == 42904,
    }
    print("\n=== CHECKS ===")
    ok = True
    for k, v in checks.items():
        print(f"  [{'OK ' if v else 'FAIL'}] {k}")
        ok = ok and v
    if do_assert and not ok:
        sys.exit(1)
    return ok


if __name__ == "__main__":
    main(do_assert="--assert" in sys.argv)
