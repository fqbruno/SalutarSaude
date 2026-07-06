"""
Motor ALTERNATIVO em pandas — materializa o mesmo datalake medalhao sem Spark/Java.

Existe porque o Spark exige JVM (setup pesado). Este engine reproduz 1:1 as regras
de limpeza e modelagem da versao PySpark (bronze/silver/gold), gravando os buckets em
`datalake/<camada>/<tabela>`. Formato: parquet se houver engine (pyarrow/fastparquet);
senao, CSV — controlado por config/ambiente.

    python -m pipeline.run_pipeline

Os numeros sao os mesmos travados por tests/verify_reference.py.
"""
from __future__ import annotations
import os
import datetime
import pandas as pd

from . import config

HOJE = config.DATA_REFERENCIA


# ---------------------------------------------------------------------------
# Parsers (identicos ao harness e espelhando pipeline/cleaning.py)
# ---------------------------------------------------------------------------
def parse_date(s):
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    s = str(s).strip()
    if s == "" or s.lower() == "nan":
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def parse_money(s):
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    s = str(s).replace("R$", "").strip()
    if s == "" or s.lower() == "nan":
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


_UF_MAP = {
    "sao paulo": "SP", "são paulo": "SP", "rio de janeiro": "RJ", "minas gerais": "MG",
    "bahia": "BA", "parana": "PR", "paraná": "PR", "pernambuco": "PE", "ceara": "CE",
    "ceará": "CE", "rio grande do sul": "RS", "santa catarina": "SC", "goias": "GO",
    "goiás": "GO", "distrito federal": "DF",
}
_UF_SIGLAS = {"AC","AL","AP","AM","BA","CE","DF","ES","GO","MA","MT","MS","MG","PA",
              "PB","PR","PE","PI","RJ","RN","RS","RO","RR","SC","SP","SE","TO"}


def norm_uf(s):
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None
    t = str(s).strip()
    if t.upper() in _UF_SIGLAS:
        return t.upper()
    return _UF_MAP.get(t.lower())


def norm_sexo(s):
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return "Desconhecido"
    t = str(s).strip().upper()
    if t in ("M", "MASCULINO"):
        return "M"
    if t in ("F", "FEMININO"):
        return "F"
    return "Desconhecido"


def norm_status(s):
    return None if s is None else str(s).strip().upper()


def to_bool(s):
    return str(s).strip().lower() in ("sim", "s", "true", "1") if s is not None else None


# ---------------------------------------------------------------------------
# IO dos buckets
# ---------------------------------------------------------------------------
def _fmt():
    """Escolhe parquet se houver engine; senao CSV."""
    try:
        import pyarrow  # noqa
        return "parquet"
    except Exception:
        try:
            import fastparquet  # noqa
            return "parquet"
        except Exception:
            return "csv"


def _write(df: pd.DataFrame, camada_dir: str, nome: str, fmt: str):
    os.makedirs(camada_dir, exist_ok=True)
    if fmt == "parquet":
        df.to_parquet(f"{camada_dir}/{nome}.parquet", index=False)
    else:
        df.to_csv(f"{camada_dir}/{nome}.csv", index=False)


# ---------------------------------------------------------------------------
def rodar_gate(raw: dict, notifier) -> "GateQualidade":
    """Gate de qualidade RAW -> Bronze (enunciado 1.4): schema, unicidade, nao-nulo,
    integridade referencial, ranges e freshness. Bloqueia se um teste critico falha."""
    from .quality import GateQualidade
    gate = GateQualidade(notifier)
    for nome, (_arq, pk) in config.RAW_SOURCES.items():
        df = raw[nome]
        gate.esperar_colunas(df, nome, [pk])
        gate.esperar_min_linhas(df, nome, config.EXPECTATIONS["raw_min_rows"][nome])
        gate.esperar_pk_unica(df, nome, pk)
        gate.esperar_nao_nulo(df, nome, pk, critico=True)
    gate.esperar_nao_nulo(raw["contratos"], "contratos", "num_vidas", critico=True)
    gate.esperar_integridade(raw["utilizacao"], "beneficiario_id",
                             raw["beneficiarios"], "beneficiario_id", "utilizacao")
    gate.esperar_range(raw["utilizacao"], "utilizacao", "valor_sinistro",
                       config.EXPECTATIONS["valor_sinistro_min"],
                       config.EXPECTATIONS["valor_sinistro_max"], parser=parse_money)
    datas = raw["utilizacao"]["data_evento"].map(parse_date)
    gate.esperar_freshness("utilizacao", "data_evento", datas, HOJE)
    return gate


def run(notifier=None):
    from .alerts import Notifier
    notifier = notifier or Notifier(canais=["log"])
    fmt = _fmt()
    print(f"[pandas_engine] formato dos buckets: {fmt}")
    raw = {}
    for nome, (arq, _pk) in config.RAW_SOURCES.items():
        raw[nome] = pd.read_csv(f"{config.RAW_DIR}/{arq}", dtype=str)

    # --- GATE DE QUALIDADE (bloqueia antes da Bronze) ---
    gate = rodar_gate(raw, notifier)
    print(gate.resumo())
    if not gate.aprovado:
        notifier.alerta("ERRO", "Ingestao BLOQUEADA",
                        "Gate critico reprovado — nada gravado no datalake.")
        return {"gate_aprovado": False}

    # ---------------- BRONZE (raw + metadados SCD2) ----------------
    ingestion_ts = datetime.datetime.now().isoformat(timespec="seconds")
    for nome, df in raw.items():
        b = df.copy()
        b["_ingestion_ts"] = ingestion_ts
        b["_valid_from"] = str(HOJE)
        b["_valid_to"] = None
        b["_is_current"] = True
        _write(b, config.BRONZE_DIR, nome, fmt)

    # ---------------- SILVER ----------------
    # operadoras
    ope = raw["operadoras"].copy()
    ope["operadora_id"] = ope["operadora_id"].astype(int)
    _write(ope, config.SILVER_DIR, "operadoras", fmt)

    # planos
    pla = raw["planos"].copy()
    pla["plano_id"] = pla["plano_id"].astype(int)
    pla["operadora_id"] = pla["operadora_id"].astype(int)
    pla["coparticipacao_bool"] = pla["coparticipacao"].map(to_bool)
    pla["preco_vida_mes"] = pla["preco_vida_mes"].map(parse_money)
    _write(pla, config.SILVER_DIR, "planos", fmt)

    # corretores
    cor = raw["corretores"].copy()
    cor["corretor_id"] = cor["corretor_id"].astype(int)
    cor["data_admissao"] = cor["data_admissao"].map(parse_date)
    _write(cor, config.SILVER_DIR, "corretores", fmt)

    # empresas (dedupe: empresa_id 8 vem duplicado no RAW)
    emp = raw["empresas"].copy()
    dup_emp = int(emp.duplicated(subset=["empresa_id"], keep="first").sum())
    emp = emp.drop_duplicates(subset=["empresa_id"], keep="first").copy()
    emp["empresa_id"] = emp["empresa_id"].astype(int)
    emp["uf"] = emp["uf"].map(norm_uf)
    emp["data_inicio_relacionamento"] = emp["data_inicio_relacionamento"].map(parse_date)
    n_uf_null = int(emp["uf"].isna().sum())
    _write(emp, config.SILVER_DIR, "empresas", fmt)

    # contratos (dedupe + tipos + A4)
    con = raw["contratos"].copy()
    dup = int(con.duplicated(subset=["contrato_id"], keep="first").sum())
    con = con.drop_duplicates(subset=["contrato_id"], keep="first").copy()
    for c in ["contrato_id", "empresa_id", "plano_id", "corretor_id", "num_vidas"]:
        con[c] = con[c].astype(int)
    con["data_venda"] = con["data_venda"].map(parse_date)
    con["vigencia_inicio"] = con["vigencia_inicio"].map(parse_date)
    con["vigencia_fim"] = con["vigencia_fim"].map(parse_date)
    con["status"] = con["status"].map(norm_status)
    con["_valor_raw"] = con["valor_mensal"].map(parse_money)
    preco_by_plano = pla.set_index("plano_id")["preco_vida_mes"].to_dict()
    con["flag_valor_imputado"] = con["_valor_raw"].isna()
    con["valor_mensal"] = con.apply(
        lambda r: r["_valor_raw"] if pd.notna(r["_valor_raw"])
        else (preco_by_plano.get(r["plano_id"], float("nan")) * r["num_vidas"]), axis=1)
    con = con.drop(columns=["_valor_raw"])
    n_imp = int(con["flag_valor_imputado"].sum())
    _write(con, config.SILVER_DIR, "contratos", fmt)

    # beneficiarios
    ben = raw["beneficiarios"].copy()
    for c in ["beneficiario_id", "contrato_id", "empresa_id"]:
        ben[c] = ben[c].astype(int)
    ben["sexo"] = ben["sexo"].map(norm_sexo)
    ben["data_nascimento"] = ben["data_nascimento"].map(parse_date)
    ben["data_adesao"] = ben["data_adesao"].map(parse_date)
    ben["data_cancelamento"] = ben["data_cancelamento"].map(parse_date)
    ben["ativo"] = ben["data_cancelamento"].isna()
    _write(ben, config.SILVER_DIR, "beneficiarios", fmt)

    # utilizacao + quarentena
    uti = raw["utilizacao"].copy()
    uti["evento_id"] = uti["evento_id"].astype(int)
    uti["beneficiario_id"] = uti["beneficiario_id"].astype(int)
    uti["data_evento"] = uti["data_evento"].map(parse_date)
    uti["valor_sinistro"] = uti["valor_sinistro"].map(parse_money)
    validos = set(ben["beneficiario_id"])
    uti["_orfao"] = ~uti["beneficiario_id"].isin(validos)
    uti["_pos_corte"] = uti["data_evento"].map(lambda d: d is not None and d > HOJE)
    uti["motivo_quarentena"] = None
    uti.loc[uti["_orfao"], "motivo_quarentena"] = "beneficiario_orfao"
    uti.loc[(~uti["_orfao"]) & uti["_pos_corte"], "motivo_quarentena"] = "evento_pos_referencia"
    quar = uti[uti["motivo_quarentena"].notna()].drop(columns=["_orfao", "_pos_corte"])
    limpa = uti[uti["motivo_quarentena"].isna()].drop(
        columns=["_orfao", "_pos_corte", "motivo_quarentena"])
    _write(quar, config.QUARANTINE_DIR, "utilizacao", fmt)
    _write(limpa, config.SILVER_DIR, "utilizacao", fmt)

    # ---------------- GOLD ----------------
    _write(ope, config.GOLD_DIR, "dim_operadora", fmt)
    _write(pla[["plano_id", "operadora_id", "plano_nome", "segmentacao", "acomodacao",
                "coparticipacao_bool", "preco_vida_mes"]]
           .rename(columns={"coparticipacao_bool": "tem_coparticipacao"}),
           config.GOLD_DIR, "dim_plano", fmt)
    _write(cor, config.GOLD_DIR, "dim_corretor", fmt)
    _write(emp, config.GOLD_DIR, "dim_empresa", fmt)

    dben = ben.copy()
    dben["idade"] = dben["data_nascimento"].map(
        lambda d: int((HOJE - d).days // 365.25) if d else None)
    def faixa(i):
        if i is None: return None
        return ("0-17" if i < 18 else "18-29" if i < 30 else "30-44" if i < 45
                else "45-59" if i < 60 else "60+")
    dben["faixa_etaria"] = dben["idade"].map(faixa)
    _write(dben, config.GOLD_DIR, "dim_beneficiario", fmt)

    # dim_data
    dmin = min(d for d in con["vigencia_inicio"] if d)
    dias = pd.date_range(dmin, HOJE, freq="D")
    dim_data = pd.DataFrame({"data": dias.date})
    dd = pd.DatetimeIndex(dias)
    dim_data["ano"] = dd.year; dim_data["mes"] = dd.month
    dim_data["ano_mes"] = dd.strftime("%Y-%m")
    dim_data["trimestre"] = dd.quarter
    _write(dim_data, config.GOLD_DIR, "dim_data", fmt)

    # fato_vendas
    fv = con.copy()
    fv["valor_anual"] = fv["valor_mensal"] * config.ANUALIZACAO_FATOR
    fv["is_renovacao"] = fv["status"] == "RENOVADO"
    fv["is_cancelado"] = fv["status"] == "CANCELADO"
    fv["is_vigente"] = fv.apply(
        lambda r: r["vigencia_inicio"] is not None and r["vigencia_fim"] is not None
        and r["vigencia_inicio"] <= HOJE <= r["vigencia_fim"], axis=1)
    fv = fv[["contrato_id", "empresa_id", "plano_id", "corretor_id", "data_venda",
             "vigencia_inicio", "vigencia_fim", "num_vidas", "valor_mensal", "valor_anual",
             "status", "is_renovacao", "is_cancelado", "is_vigente", "flag_valor_imputado"]]
    _write(fv, config.GOLD_DIR, "fato_vendas", fmt)

    # fato_utilizacao
    b2c = ben.set_index("beneficiario_id")[["contrato_id", "empresa_id"]]
    c2p = con.set_index("contrato_id")["plano_id"]
    fu = limpa.merge(b2c, left_on="beneficiario_id", right_index=True, how="left")
    fu["plano_id"] = fu["contrato_id"].map(c2p)
    fu["ano_mes"] = fu["data_evento"].map(lambda d: d.strftime("%Y-%m") if d else None)
    fu = fu[["evento_id", "beneficiario_id", "contrato_id", "empresa_id", "plano_id",
             "data_evento", "tipo_evento", "especialidade", "valor_sinistro", "ano_mes"]]
    _write(fu, config.GOLD_DIR, "fato_utilizacao", fmt)

    # ---------------- Sinistralidade ----------------
    # receita mensal pro-rata: explode meses ativos por contrato
    def meses_ativos(vi, vf):
        if vi is None or vf is None:
            return []
        end = min(vf, HOJE)
        out, y, m = [], vi.year, vi.month
        while (y, m) <= (end.year, end.month):
            out.append(f"{y:04d}-{m:02d}")
            m += 1
            if m > 12:
                m = 1; y += 1
        return out
    rows = []
    for _, r in con.iterrows():
        for am in meses_ativos(r["vigencia_inicio"], r["vigencia_fim"]):
            rows.append((r["empresa_id"], am, r["valor_mensal"], r["num_vidas"], r["contrato_id"]))
    receita = pd.DataFrame(rows, columns=["empresa_id", "ano_mes", "valor_mensal", "num_vidas", "contrato_id"])
    receita = receita.groupby(["empresa_id", "ano_mes"]).agg(
        receita_mes=("valor_mensal", "sum"),
        vidas_contratadas=("num_vidas", "sum"),
        contratos_ativos=("contrato_id", "nunique")).reset_index()

    sin = fu.dropna(subset=["ano_mes"]).groupby(["empresa_id", "ano_mes"]).agg(
        sinistro_mes=("valor_sinistro", "sum"),
        eventos_mes=("evento_id", "count"),
        vidas_amostradas_ativas=("beneficiario_id", "nunique")).reset_index()

    mensal = receita.merge(sin, on=["empresa_id", "ano_mes"], how="outer")
    for c in ["receita_mes", "sinistro_mes", "vidas_contratadas", "contratos_ativos",
              "eventos_mes", "vidas_amostradas_ativas"]:
        mensal[c] = mensal[c].fillna(0)
    mensal["sinistralidade_mes"] = mensal.apply(
        lambda r: r["sinistro_mes"] / r["receita_mes"] if r["receita_mes"] > 0 else None, axis=1)
    mensal = mensal.merge(
        emp[["empresa_id", "empresa_nome", "setor", "porte", "uf"]], on="empresa_id", how="left")
    mensal = mensal.sort_values(["empresa_id", "ano_mes"])
    _write(mensal, config.GOLD_DIR, "gold_sinistralidade_mensal_empresa", fmt)

    # janela 12m + limiar de risco
    ini = (HOJE.replace(day=1) - pd.DateOffset(months=11)).date()
    def in_12m(am):
        y, m = map(int, am.split("-"))
        return (y, m) >= (ini.year, ini.month) and (y, m) <= (HOJE.year, HOJE.month)
    jan = mensal[mensal["ano_mes"].map(in_12m)]
    emp12 = jan.groupby(["empresa_id", "empresa_nome", "setor", "porte", "uf"]).agg(
        receita_12m=("receita_mes", "sum"),
        sinistro_12m=("sinistro_mes", "sum"),
        vidas_medias=("vidas_contratadas", "mean")).reset_index()
    emp12["sinistralidade_12m"] = emp12.apply(
        lambda r: r["sinistro_12m"] / r["receita_12m"] if r["receita_12m"] > 0 else None, axis=1)
    metodo = config.SINISTRALIDADE_METODO_LIMIAR
    if metodo == "absoluto":
        limiar = config.SINISTRALIDADE_LIMIAR_ABSOLUTO
    else:
        p = 0.75 if metodo == "quartil_superior" else 0.90
        limiar = emp12["sinistralidade_12m"].quantile(p)
    emp12["limiar_risco"] = limiar
    emp12["flag_risco"] = emp12["sinistralidade_12m"] > limiar
    emp12["metodo_limiar"] = metodo
    emp12 = emp12.sort_values("sinistralidade_12m", ascending=False)
    _write(emp12, config.GOLD_DIR, "gold_sinistralidade_empresa_12m", fmt)

    resumo = {
        "gate_aprovado": True,
        "formato": fmt,
        "dedupe_contratos": dup, "dedupe_empresas": dup_emp,
        "imputados": n_imp, "uf_nao_mapeada": n_uf_null,
        "silver_contratos": len(con), "silver_utilizacao": len(limpa),
        "quarentena": len(quar),
        "sinistralidade_agregada": round(mensal["sinistro_mes"].sum() / mensal["receita_mes"].sum(), 4),
        "empresas_em_risco": int(emp12["flag_risco"].sum()),
    }
    print("[pandas_engine] resumo:", resumo)
    return resumo


if __name__ == "__main__":
    run()
