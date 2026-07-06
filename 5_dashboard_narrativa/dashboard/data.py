"""
Camada de dados do dashboard (Parte 3) — funcoes puras em pandas.

Suporta filtros globais (janela, setor, porte, operadora, regiao) e drill-downs
(empresa -> sinistralidade mensal; corretor -> contratos). Reutilizada pelo app
Streamlit e pelo gerador de PDF. Le os buckets Gold (parquet ou csv). Sem Spark/DuckDB.
"""
from __future__ import annotations
import os
import functools
from dataclasses import dataclass, field
import pandas as pd

from pipeline import config

G = config.GOLD_DIR
REF = pd.Timestamp(config.DATA_REFERENCIA)


def _load(nome):
    for ext, r in ((".parquet", pd.read_parquet), (".csv", pd.read_csv)):
        p = os.path.join(G, nome + ext)
        if os.path.exists(p):
            try:
                return r(p)
            except Exception:
                continue
    raise FileNotFoundError(nome)


@functools.lru_cache(maxsize=1)
def _dims():
    return {
        "dp": _load("dim_plano"),
        "do": _load("dim_operadora"),
        "de": _load("dim_empresa"),
        "dc": _load("dim_corretor"),
        "s12": _load("gold_sinistralidade_empresa_12m"),
        "mens": _load("gold_sinistralidade_mensal_empresa"),
    }


@functools.lru_cache(maxsize=1)
def fato_vendas_enriquecido() -> pd.DataFrame:
    """fato_vendas + atributos de plano/operadora/empresa/corretor (para filtrar)."""
    d = _dims()
    fv = _load("fato_vendas").copy()
    fv["data_venda"] = pd.to_datetime(fv["data_venda"])
    fv["vigencia_fim"] = pd.to_datetime(fv["vigencia_fim"])
    fv = (fv
          .merge(d["dp"][["plano_id", "operadora_id", "plano_nome", "segmentacao"]], on="plano_id", how="left")
          .merge(d["do"], on="operadora_id", how="left")
          .merge(d["de"][["empresa_id", "empresa_nome", "setor", "porte", "uf"]], on="empresa_id", how="left")
          .merge(d["dc"][["corretor_id", "corretor_nome", "senioridade", "regiao"]], on="corretor_id", how="left"))
    return fv


# --- Opcoes de filtro (para popular os widgets) ------------------------------
def opcoes() -> dict:
    d = _dims()
    return {
        "setores": sorted(d["de"].setor.dropna().unique().tolist()),
        "portes": sorted(d["de"].porte.dropna().unique().tolist()),
        "operadoras": sorted(d["do"].operadora_nome.dropna().unique().tolist()),
        "regioes": sorted(d["dc"].regiao.dropna().unique().tolist()),
    }


@dataclass(frozen=True)
class Filtro:
    meses: int = 12
    setores: tuple = field(default_factory=tuple)
    portes: tuple = field(default_factory=tuple)
    operadoras: tuple = field(default_factory=tuple)
    regioes: tuple = field(default_factory=tuple)


def _aplicar(fv: pd.DataFrame, f: Filtro, usar_janela=True) -> pd.DataFrame:
    d = fv
    if usar_janela and f.meses:
        ini = REF - pd.DateOffset(months=f.meses)
        d = d[(d.data_venda > ini) & (d.data_venda <= REF)]
    if f.setores:
        d = d[d.setor.isin(f.setores)]
    if f.portes:
        d = d[d.porte.isin(f.portes)]
    if f.operadoras:
        d = d[d.operadora_nome.isin(f.operadoras)]
    if f.regioes:
        d = d[d.regiao.isin(f.regioes)]
    return d


# --- Painel 1: visao geral de vendas -----------------------------------------
def vendas_por_mes(f: Filtro) -> pd.DataFrame:
    # ignora a janela (serie historica completa), mas respeita os demais filtros
    d = _aplicar(fato_vendas_enriquecido(), f, usar_janela=False)
    d = d.assign(ano_mes=d.data_venda.dt.strftime("%Y-%m"))
    g = (d.groupby("ano_mes")
           .agg(contratos=("contrato_id", "count"), vidas=("num_vidas", "sum"),
                premio=("valor_mensal", "sum")).reset_index().sort_values("ano_mes"))
    g["ticket_medio"] = g.premio / g.contratos
    return g


# --- Painel 2: corretores ----------------------------------------------------
def corretores(f: Filtro) -> pd.DataFrame:
    d = _aplicar(fato_vendas_enriquecido(), f)
    g = (d.groupby(["corretor_id", "corretor_nome", "senioridade", "regiao"])
           .agg(valor_vendido=("valor_mensal", "sum"), contratos=("contrato_id", "count"),
                vidas=("num_vidas", "sum")).reset_index()
           .sort_values("valor_vendido", ascending=False))
    return g


def contratos_do_corretor(f: Filtro, corretor_nome: str) -> pd.DataFrame:
    d = _aplicar(fato_vendas_enriquecido(), f)
    d = d[d.corretor_nome == corretor_nome]
    return d[["contrato_id", "empresa_nome", "plano_nome", "operadora_nome", "status",
              "data_venda", "num_vidas", "valor_mensal"]].sort_values("data_venda")


# --- Painel 3: distribuicao por operadora/plano ------------------------------
def distribuicao(f: Filtro) -> pd.DataFrame:
    d = _aplicar(fato_vendas_enriquecido(), f)
    g = (d.groupby(["operadora_nome", "segmentacao"])
           .agg(premio_mensal=("valor_mensal", "sum"), contratos=("contrato_id", "count"),
                vidas=("num_vidas", "sum")).reset_index())
    return g


# --- Painel 4: risco / sinistralidade ----------------------------------------
def sinistralidade(f: Filtro) -> pd.DataFrame:
    s = _dims()["s12"].copy()
    if f.setores:
        s = s[s.setor.isin(f.setores)]
    if f.portes:
        s = s[s.porte.isin(f.portes)]
    return s.sort_values("sinistralidade_12m", ascending=False)


def sinistralidade_mensal(empresa_nome: str) -> pd.DataFrame:
    m = _dims()["mens"]
    d = m[m.empresa_nome == empresa_nome].copy().sort_values("ano_mes")
    return d[["ano_mes", "receita_mes", "sinistro_mes", "sinistralidade_mes",
              "vidas_contratadas", "eventos_mes"]]


def contratos_a_expirar(f: Filtro, dias: int = 30) -> pd.DataFrame:
    d = _aplicar(fato_vendas_enriquecido(), f, usar_janela=False)
    exp = d[(d.vigencia_fim > REF) & (d.vigencia_fim <= REF + pd.Timedelta(days=dias))]
    return exp[["contrato_id", "empresa_nome", "plano_nome", "corretor_nome", "status",
                "vigencia_fim", "num_vidas", "valor_mensal", "valor_anual"]].sort_values("vigencia_fim")


@functools.lru_cache(maxsize=1)
def utilizacao_enriquecida() -> pd.DataFrame:
    """fato_utilizacao + adesao/faixa/sexo do beneficiario + plano/empresa (para coorte e RFM)."""
    d = _dims()
    fu = _load("fato_utilizacao").copy()
    fu["data_evento"] = pd.to_datetime(fu["data_evento"])
    ben = _load("dim_beneficiario").copy()
    ben["data_adesao"] = pd.to_datetime(ben["data_adesao"])
    fu = (fu
          .merge(ben[["beneficiario_id", "data_adesao", "faixa_etaria", "sexo"]], on="beneficiario_id", how="left")
          .merge(d["dp"][["plano_id", "operadora_id", "segmentacao"]], on="plano_id", how="left")
          .merge(d["do"], on="operadora_id", how="left")
          .merge(d["de"][["empresa_id", "setor", "porte"]], on="empresa_id", how="left"))
    fu["sem_desde_adesao"] = ((fu.data_evento - fu.data_adesao).dt.days // 7).clip(lower=0)
    return fu


def _aplicar_util(df: pd.DataFrame, f: Filtro) -> pd.DataFrame:
    d = df
    if f.setores:
        d = d[d.setor.isin(f.setores)]
    if f.portes:
        d = d[d.porte.isin(f.portes)]
    if f.operadoras:
        d = d[d.operadora_nome.isin(f.operadoras)]
    return d


# --- Coorte: uso nas semanas apos a adesao (exposicao normalizada) ------------
def coorte_curva(f: Filtro, max_sem: int = 78) -> pd.DataFrame:
    """Custo e eventos por vida em funcao das semanas desde a adesao.

    Denominador correto de exposicao: uma vida contribui para as semanas 0..T,
    onde T = semanas entre a adesao e a data de referencia. Assim, custo_por_vida[w]
    = custo dos eventos na semana-desde-adesao w / nº de vidas expostas na semana w.
    """
    # coorte respeita apenas setor/porte (atributos da empresa), garantindo que
    # numerador (eventos) e denominador (vidas expostas) usem o mesmo recorte.
    u = utilizacao_enriquecida()
    if f.setores:
        u = u[u.setor.isin(f.setores)]
    if f.portes:
        u = u[u.porte.isin(f.portes)]
    ben = _load("dim_beneficiario").copy()
    ben["data_adesao"] = pd.to_datetime(ben["data_adesao"])
    ben = ben.merge(_dims()["de"][["empresa_id", "setor", "porte"]], on="empresa_id", how="left")
    ben["exp_sem"] = ((REF - ben.data_adesao).dt.days // 7).clip(lower=0)
    if f.setores:
        ben = ben[ben.setor.isin(f.setores)]
    if f.portes:
        ben = ben[ben.porte.isin(f.portes)]
    semanas = list(range(0, max_sem + 1))
    vidas_exp = [int((ben.exp_sem >= w).sum()) for w in semanas]
    custo = u.groupby("sem_desde_adesao").valor_sinistro.sum()
    ev = u.groupby("sem_desde_adesao").size()
    out = pd.DataFrame({"semana": semanas, "vidas_expostas": vidas_exp})
    out["custo"] = out.semana.map(custo).fillna(0.0)
    out["eventos"] = out.semana.map(ev).fillna(0).astype(int)
    out["custo_por_vida"] = out.custo / out.vidas_expostas.replace(0, pd.NA)
    out["eventos_por_1000"] = out.eventos / out.vidas_expostas.replace(0, pd.NA) * 1000
    return out


def coorte_heatmap(f: Filtro, max_mes: int = 12) -> pd.DataFrame:
    """Matriz coorte (mes de adesao) x meses desde a adesao -> custo por vida."""
    u = _aplicar_util(utilizacao_enriquecida(), f).copy()
    u["coorte"] = u.data_adesao.dt.strftime("%Y-%m")
    u["mes_desde"] = (u.sem_desde_adesao // 4).clip(upper=max_mes)
    ben = _load("dim_beneficiario").copy()
    ben["data_adesao"] = pd.to_datetime(ben["data_adesao"])
    ben["coorte"] = ben.data_adesao.dt.strftime("%Y-%m")
    vidas = ben.groupby("coorte").beneficiario_id.nunique()
    g = u.groupby(["coorte", "mes_desde"]).valor_sinistro.sum().reset_index()
    g["vidas_coorte"] = g.coorte.map(vidas)
    g["custo_por_vida"] = g.valor_sinistro / g.vidas_coorte
    mat = g.pivot(index="coorte", columns="mes_desde", values="custo_por_vida").fillna(0)
    return mat


# --- RFM de beneficiarios -----------------------------------------------------
def rfm(f: Filtro) -> pd.DataFrame:
    u = _aplicar_util(utilizacao_enriquecida(), f)
    g = (u.groupby("beneficiario_id")
           .agg(recencia_sem=("data_evento", lambda s: (REF - s.max()).days // 7),
                frequencia=("evento_id", "count"),
                monetario=("valor_sinistro", "sum"),
                faixa_etaria=("faixa_etaria", "first"),
                setor=("setor", "first"), porte=("porte", "first")).reset_index())
    if len(g) < 5:
        return g.assign(R=0, F=0, M=0, segmento="(amostra insuficiente)")

    def score(serie, invert=False):
        try:
            q = pd.qcut(serie.rank(method="first"), 5, labels=[1, 2, 3, 4, 5])
        except ValueError:
            return pd.Series(3, index=serie.index)
        q = q.astype(int)
        return (6 - q) if invert else q
    g["R"] = score(g.recencia_sem, invert=True)   # recente = score alto
    g["F"] = score(g.frequencia)
    g["M"] = score(g.monetario)

    def seg(r):
        if r.M >= 4 and r.F >= 4 and r.R >= 4:
            return "Alto custo ativo (gestao de caso)"
        if r.M >= 4 and r.R >= 4:
            return "Evento agudo recente"
        if r.F >= 4 and r.M <= 2:
            return "Uso frequente baixo custo"
        if r.R <= 2:
            return "Dormente"
        return "Ocasional"
    g["segmento"] = g.apply(seg, axis=1)
    return g.sort_values("monetario", ascending=False)


def rfm_resumo(f: Filtro) -> pd.DataFrame:
    g = rfm(f)
    r = (g.groupby("segmento")
           .agg(beneficiarios=("beneficiario_id", "count"),
                custo_total=("monetario", "sum"),
                freq_media=("frequencia", "mean"),
                recencia_media=("recencia_sem", "mean")).reset_index())
    r["custo_share"] = r.custo_total / r.custo_total.sum()
    return r.sort_values("custo_total", ascending=False)


# --- Analises de custo/insights (portadas do deep dive para o dashboard) ------
def concentracao_custo(f: Filtro) -> tuple[pd.DataFrame, dict]:
    """Curva de Lorenz do custo por beneficiario + percentis de concentracao."""
    u = _aplicar_util(utilizacao_enriquecida(), f)
    bc = u.groupby("beneficiario_id").valor_sinistro.sum().sort_values(ascending=False)
    if bc.empty:
        return pd.DataFrame({"pct_benef": [], "pct_custo": []}), {}
    cum = bc.cumsum() / bc.sum()
    n = len(bc)
    curva = pd.DataFrame({
        "pct_benef": [(i + 1) / n * 100 for i in range(n)],
        "pct_custo": (cum.values * 100),
    })
    marcos = {}
    for p in (0.01, 0.05, 0.10, 0.20):
        k = max(1, int(round(n * p)))
        marcos[f"top_{int(p*100)}"] = float(cum.iloc[k - 1] * 100)
    return curva, marcos


def custo_por_tipo_evento(f: Filtro) -> pd.DataFrame:
    u = _aplicar_util(utilizacao_enriquecida(), f)
    g = (u.groupby("tipo_evento")
           .agg(custo=("valor_sinistro", "sum"), eventos=("evento_id", "count"),
                ticket_medio=("valor_sinistro", "mean")).reset_index())
    g["share"] = g.custo / g.custo.sum() if g.custo.sum() else 0
    return g.sort_values("custo", ascending=False)


def custo_por_especialidade(f: Filtro) -> pd.DataFrame:
    u = _aplicar_util(utilizacao_enriquecida(), f)
    g = (u.groupby("especialidade")
           .agg(custo=("valor_sinistro", "sum"), eventos=("evento_id", "count")).reset_index())
    g["share"] = g.custo / g.custo.sum() if g.custo.sum() else 0
    return g.sort_values("custo", ascending=False)


def surto_mensal(f: Filtro) -> pd.DataFrame:
    u = _aplicar_util(utilizacao_enriquecida(), f).copy()
    u["ano_mes"] = u.data_evento.dt.strftime("%Y-%m")
    g = (u.groupby("ano_mes")
           .agg(sinistro=("valor_sinistro", "sum"), eventos=("evento_id", "count")).reset_index()
           .sort_values("ano_mes"))
    return g


def sinistralidade_por_setor(f: Filtro) -> pd.DataFrame:
    s = _dims()["s12"].copy()
    if f.setores:
        s = s[s.setor.isin(f.setores)]
    if f.portes:
        s = s[s.porte.isin(f.portes)]
    g = (s.groupby("setor").agg(sinistro=("sinistro_12m", "sum"), receita=("receita_12m", "sum"),
                                empresas=("empresa_id", "count")).reset_index())
    g["sinistralidade"] = g.sinistro / g.receita
    return g.sort_values("sinistralidade", ascending=False)


def kpis(f: Filtro) -> dict:
    d = _aplicar(fato_vendas_enriquecido(), f)
    s = sinistralidade(f)
    exp = contratos_a_expirar(f)
    ratio = s.sinistro_12m.sum() / s.receita_12m.sum() if s.receita_12m.sum() else 0
    return {
        "contratos_periodo": len(d),
        "vidas_periodo": int(d.num_vidas.sum()),
        "premio_periodo": float(d.valor_mensal.sum()),
        "sinistralidade_12m": ratio,
        "empresas_risco": int(s.flag_risco.sum()),
        "risco_anual_expira": float(exp.valor_anual.sum()),
    }
