"""
Dashboard executivo interativo — Salutar Saúde (Parte 3, v3).

    pip install streamlit plotly
    streamlit run dashboard/app.py

Produto de dados interno: filtros globais, navegação por abas, gráficos interativos
(Plotly) e drill-downs. Inclui análise de coorte (uso após a adesão) e RFM de
beneficiários. Lê a camada Gold (parquet/csv). Sem Spark/DuckDB.

v3: camada visual refeita — tema sóbrio sem emojis, cards de KPI, tipografia e
espaçamentos consistentes, formatação BR nos eixos/tabelas, cores do RFM na paleta.
"""
from __future__ import annotations
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from dashboard import data

# ------------------------------------------------------------------ tema visual
AZUL, VERM, VERDE = "#14476b", "#c0392b", "#1e8060"
LARANJA, ROXO, CINZA = "#e08a1e", "#7d3c98", "#566573"
PALETA = [AZUL, LARANJA, VERDE, ROXO, "#2980b9", CINZA]
ESCALA_SEQ = "dense"
TINTA, TINTA_SUAVE, GRADE = "#22303c", "#5b6b7b", "#eef1f6"
FONTE = "'Source Sans Pro', 'Segoe UI', -apple-system, sans-serif"

# cores fixas por segmento RFM (alinhadas à paleta)
SEG_CORES = {
    "Alto custo ativo (gestao de caso)": VERM,
    "Evento agudo recente": LARANJA,
    "Uso frequente baixo custo": "#2980b9",
    "Ocasional": VERDE,
    "Dormente": CINZA,
    "(amostra insuficiente)": CINZA,
}

px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = PALETA

st.set_page_config(page_title="Salutar Saúde — Painel Executivo", layout="wide",
                   initial_sidebar_state="expanded")

st.markdown(f"""
<style>
  .block-container {{padding-top: 1.6rem; padding-bottom: 2.5rem; max-width: 1240px;}}
  h1, h2, h3 {{color: #1f3a53; font-weight: 700;}}

  /* cabeçalho */
  .topo {{display:flex; justify-content:space-between; align-items:flex-end;
         border-bottom:3px solid {AZUL}; padding-bottom:.8rem; margin-bottom:1.1rem;}}
  .topo h1 {{font-size:1.7rem; margin:0; line-height:1.15;}}
  .topo p  {{margin:.15rem 0 0; color:{TINTA_SUAVE}; font-size:.95rem;}}
  .topo .badge {{background:#f4f7fb; border:1px solid #dbe4ee; border-radius:999px;
         color:{AZUL}; font-size:.8rem; font-weight:600; padding:.35rem .9rem;
         white-space:nowrap;}}

  /* cards de KPI */
  [data-testid="stMetric"] {{background:#ffffff; border:1px solid #e2e8f0;
     border-top:3px solid {AZUL}; border-radius:10px; padding:14px 16px 12px;
     box-shadow:0 1px 3px rgba(16,42,67,.06);}}
  [data-testid="stMetricLabel"] p {{font-size:.72rem; text-transform:uppercase;
     letter-spacing:.05em; color:#64748b; font-weight:600;}}
  [data-testid="stMetricValue"] {{color:{AZUL}; font-size:1.45rem; font-weight:700;}}

  /* abas */
  .stTabs [data-baseweb="tab-list"] {{gap:.25rem; border-bottom:1px solid #e2e8f0;}}
  .stTabs [data-baseweb="tab"] {{font-size:14px; font-weight:600; color:{TINTA_SUAVE};
     padding:.45rem .9rem;}}
  .stTabs [aria-selected="true"] {{color:{AZUL};}}
  .stTabs [data-baseweb="tab-highlight"] {{background-color:{AZUL};}}

  /* títulos de seção dentro das abas */
  .sec {{margin:1.2rem 0 .4rem;}}
  .sec h3 {{font-size:1.02rem; margin:0;}}
  .sec p {{margin:.15rem 0 0; color:{TINTA_SUAVE}; font-size:.86rem;}}

  /* sidebar e botões */
  section[data-testid="stSidebar"] {{background:#f7f9fc; border-right:1px solid #e8edf3;}}
  .stDownloadButton button {{border:1px solid #cbd5e1; border-radius:8px;
     color:{AZUL}; font-weight:600; background:#fff;}}
  .stDownloadButton button:hover {{border-color:{AZUL};}}
</style>
""", unsafe_allow_html=True)


def brl(v: float) -> str:
    return f"R$ {v:,.0f}".replace(",", ".")


def inteiro(v) -> str:
    return f"{int(v):,}".replace(",", ".")


def sec(titulo: str, subtitulo: str | None = None):
    sub = f"<p>{subtitulo}</p>" if subtitulo else ""
    st.markdown(f"<div class='sec'><h3>{titulo}</h3>{sub}</div>", unsafe_allow_html=True)


def cfg_plot(fig, h=420, titulo=None):
    fig.update_layout(
        height=h,
        margin=dict(t=64 if titulo else 28, l=8, r=8, b=8),
        legend=dict(orientation="h", y=1.10, x=0, font=dict(size=12)),
        font=dict(family=FONTE, size=13, color=TINTA),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor="white", bordercolor="#e2e8f0",
                        font=dict(family=FONTE, size=12, color=TINTA)),
        separators=",.",  # formato BR: vírgula decimal, ponto de milhar
    )
    if titulo:
        fig.update_layout(title=dict(text=titulo, x=0, xanchor="left",
                                     font=dict(size=16, color="#1f3a53")))
    fig.update_xaxes(gridcolor=GRADE, zerolinecolor="#e2e8f0")
    fig.update_yaxes(gridcolor=GRADE, zerolinecolor="#e2e8f0")
    return fig


COL_BRL = lambda rotulo: st.column_config.NumberColumn(rotulo, format="R$ %.0f")
COL_DATA = lambda rotulo: st.column_config.DateColumn(rotulo, format="DD/MM/YYYY")

# ------------------------------------------------------------------ sidebar
op = data.opcoes()
st.sidebar.title("Filtros")
meses = st.sidebar.select_slider("Janela de vendas (meses)", options=[3, 6, 12, 24, 36], value=12)
setores = st.sidebar.multiselect("Setor", op["setores"], placeholder="Todos")
portes = st.sidebar.multiselect("Porte", op["portes"], placeholder="Todos")
operadoras = st.sidebar.multiselect("Operadora", op["operadoras"], placeholder="Todas")
regioes = st.sidebar.multiselect("Região do corretor", op["regioes"], placeholder="Todas")
st.sidebar.divider()
st.sidebar.caption("Os filtros recalculam todos os painéis. Vendas históricas e coortes "
                   "usam setor/porte; a janela vale para os painéis de vendas.")

F = data.Filtro(meses=meses, setores=tuple(setores), portes=tuple(portes),
                operadoras=tuple(operadoras), regioes=tuple(regioes))

# ------------------------------------------------------------------ header + KPIs
st.markdown("""
<div class="topo">
  <div>
    <h1>Salutar Saúde · Painel Executivo</h1>
    <p>Carteira, corretores, risco e utilização — produto de dados interno</p>
  </div>
  <div class="badge">Data de referência 30/06/2025 &nbsp;·&nbsp; camada Gold</div>
</div>
""", unsafe_allow_html=True)

k = data.kpis(F)
cols = st.columns(6)
cols[0].metric(f"Contratos ({meses}m)", inteiro(k["contratos_periodo"]))
cols[1].metric(f"Vidas ({meses}m)", inteiro(k["vidas_periodo"]))
cols[2].metric(f"Prêmio mensal ({meses}m)", brl(k["premio_periodo"]))
cols[3].metric("Sinistralidade 12m", f"{k['sinistralidade_12m']:.1%}".replace(".", ","))
cols[4].metric("Empresas em risco", inteiro(k["empresas_risco"]))
cols[5].metric("Receita anual em risco", brl(k["risco_anual_expira"]))

st.write("")

t1, t2, t3, t4, t7, t5, t6 = st.tabs(
    ["Vendas", "Corretores", "Operadoras & planos", "Risco & sinistralidade",
     "Análise de custo", "Coortes de uso", "RFM de beneficiários"])

# ------------------------------------------------------------------ Tab 1: Vendas
with t1:
    vm = data.vendas_por_mes(F)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=vm.ano_mes, y=vm.contratos, name="Contratos", marker_color=AZUL)
    fig.add_scatter(x=vm.ano_mes, y=vm.vidas, name="Vidas", mode="lines+markers",
                    line=dict(color=VERM, width=2), secondary_y=True)
    fig.update_yaxes(title_text="Contratos", secondary_y=False)
    fig.update_yaxes(title_text="Vidas", secondary_y=True, gridcolor="rgba(0,0,0,0)")
    st.plotly_chart(cfg_plot(fig, 420, "Volume de contratos e vidas por mês"), use_container_width=True)

    fig2 = px.line(vm, x="ano_mes", y="ticket_medio", markers=True)
    fig2.update_traces(line_color=VERDE)
    fig2.update_layout(xaxis_title="", yaxis_title="R$ por contrato")
    st.plotly_chart(cfg_plot(fig2, 300, "Ticket médio por contrato (prêmio mensal)"), use_container_width=True)

# ------------------------------------------------------------------ Tab 2: Corretores
with t2:
    cor = data.corretores(F)
    if meses == 3:
        st.info("Trimestre tem amostra pequena. Use 12+ meses para ranking robusto.")
    esq, dire = st.columns([3, 2])
    with esq:
        fig = px.bar(cor.head(15).sort_values("valor_vendido"), x="valor_vendido", y="corretor_nome",
                     orientation="h", color="senioridade", hover_data=["contratos", "vidas", "regiao"])
        fig.update_layout(xaxis_title="Valor vendido (R$)", yaxis_title="", legend_title="")
        st.plotly_chart(cfg_plot(fig, 480, "Valor vendido por corretor — top 15"), use_container_width=True)
    with dire:
        st.dataframe(cor[["corretor_nome", "senioridade", "regiao", "valor_vendido", "contratos", "vidas"]],
                     hide_index=True, use_container_width=True, height=480,
                     column_config={"corretor_nome": "Corretor", "senioridade": "Senioridade",
                                    "regiao": "Região", "valor_vendido": COL_BRL("Valor vendido"),
                                    "contratos": "Contratos", "vidas": "Vidas"})
    st.download_button("Baixar ranking (CSV)", cor.to_csv(index=False).encode(),
                       "corretores.csv", "text/csv")

    sec("Drill-down — contratos do corretor",
        "Selecione um corretor para ver os contratos vendidos na janela.")
    if len(cor):
        alvo = st.selectbox("Corretor", cor.corretor_nome.tolist(), label_visibility="collapsed")
        st.dataframe(data.contratos_do_corretor(F, alvo), hide_index=True, use_container_width=True,
                     column_config={"contrato_id": "Contrato", "empresa_nome": "Empresa",
                                    "plano_nome": "Plano", "operadora_nome": "Operadora",
                                    "status": "Status", "data_venda": COL_DATA("Data da venda"),
                                    "num_vidas": "Vidas", "valor_mensal": COL_BRL("Prêmio mensal")})

# ------------------------------------------------------------------ Tab 3: Operadoras
with t3:
    dist = data.distribuicao(F)
    if len(dist):
        fig = px.treemap(dist, path=[px.Constant("Carteira"), "operadora_nome", "segmentacao"],
                         values="premio_mensal", color="premio_mensal", color_continuous_scale=ESCALA_SEQ)
        fig.update_traces(textfont_size=14, textfont_color="white")
        fig.update_coloraxes(colorbar_title_text="R$")
        st.plotly_chart(cfg_plot(fig, 460, "Participação nas vendas — operadora e segmentação"), use_container_width=True)
        cA, cB = st.columns(2)
        po = dist.groupby("operadora_nome").premio_mensal.sum().reset_index().sort_values("premio_mensal")
        with cA:
            fig2 = px.bar(po, x="premio_mensal", y="operadora_nome", orientation="h",
                          color_discrete_sequence=[AZUL])
            fig2.update_layout(xaxis_title="Prêmio mensal (R$)", yaxis_title="")
            st.plotly_chart(cfg_plot(fig2, 380, "Prêmio por operadora"), use_container_width=True)
        ps = dist.groupby("segmentacao").premio_mensal.sum().reset_index()
        with cB:
            fig3 = px.pie(ps, values="premio_mensal", names="segmentacao", hole=0.55)
            fig3.update_traces(textinfo="percent+label", textfont_size=13)
            fig3.update_layout(showlegend=False)
            st.plotly_chart(cfg_plot(fig3, 380, "Participação por segmentação"), use_container_width=True)
    else:
        st.warning("Sem dados para os filtros selecionados.")

# ------------------------------------------------------------------ Tab 4: Risco
with t4:
    s = data.sinistralidade(F)
    if len(s):
        limiar = s.limiar_risco.iloc[0]
        top = s.head(20).copy()
        top["acima"] = top.flag_risco.map({True: "Acima do limiar", False: "Abaixo"})
        fig = px.bar(top, x="empresa_nome", y="sinistralidade_12m", color="acima",
                     color_discrete_map={"Acima do limiar": VERM, "Abaixo": AZUL},
                     hover_data=["setor", "porte", "receita_12m", "sinistro_12m"])
        fig.add_hline(y=limiar, line_dash="dash", line_color="black",
                      annotation_text=f"limiar P75 = {limiar:.0%}")
        fig.update_layout(yaxis_tickformat=".0%", xaxis_title="",
                          yaxis_title="Sinistralidade 12m", legend_title="")
        st.plotly_chart(cfg_plot(fig, 440, "Sinistralidade 12m por empresa — top 20"), use_container_width=True)

        sec("Drill-down — sinistralidade mensal da empresa",
            "Receita, sinistro e razão mês a mês da empresa selecionada.")
        alvo = st.selectbox("Empresa", s.empresa_nome.tolist(), label_visibility="collapsed")
        sm = data.sinistralidade_mensal(alvo)
        fig2 = make_subplots(specs=[[{"secondary_y": True}]])
        fig2.add_bar(x=sm.ano_mes, y=sm.receita_mes, name="Receita", marker_color=AZUL, opacity=0.55)
        fig2.add_bar(x=sm.ano_mes, y=sm.sinistro_mes, name="Sinistro", marker_color=VERM, opacity=0.6)
        fig2.add_scatter(x=sm.ano_mes, y=sm.sinistralidade_mes, name="Sinistralidade",
                         mode="lines+markers", line=dict(color="black"), secondary_y=True)
        fig2.update_yaxes(title_text="R$", secondary_y=False)
        fig2.update_yaxes(title_text="Sinistralidade", tickformat=".0%", secondary_y=True,
                          gridcolor="rgba(0,0,0,0)")
        fig2.update_layout(barmode="overlay")
        st.plotly_chart(cfg_plot(fig2, 380, f"Evolução mensal — {alvo}"), use_container_width=True)
    else:
        st.warning("Sem empresas para os filtros selecionados.")

    sec("Contratos a expirar nos próximos 30 dias",
        "Receita em risco caso não haja renovação.")
    exp = data.contratos_a_expirar(F)
    st.dataframe(exp, hide_index=True, use_container_width=True,
                 column_config={"contrato_id": "Contrato", "empresa_nome": "Empresa",
                                "plano_nome": "Plano", "corretor_nome": "Corretor",
                                "status": "Status", "vigencia_fim": COL_DATA("Fim da vigência"),
                                "num_vidas": "Vidas", "valor_mensal": COL_BRL("Prêmio mensal"),
                                "valor_anual": COL_BRL("Prêmio anual")})
    st.download_button("Baixar contratos a expirar (CSV)", exp.to_csv(index=False).encode(),
                       "contratos_a_expirar.csv", "text/csv")

# ------------------------------------------------------------------ Tab 7: Análise de custo
with t7:
    st.caption("Onde mora o custo — concentração por beneficiário, por tipo de evento, "
               "tendência mensal e sinistralidade por setor.")
    ca, cb = st.columns(2)
    with ca:
        curva, marcos = data.concentracao_custo(F)
        fig = px.area(curva, x="pct_benef", y="pct_custo")
        fig.update_traces(line_color=AZUL, fillcolor="rgba(20,71,107,0.15)")
        fig.add_shape(type="line", x0=0, y0=0, x1=100, y1=100, line=dict(color=CINZA, dash="dash"))
        for p in ("top_5", "top_10", "top_20"):
            if p in marcos:
                fig.add_vline(x=int(p.split("_")[1]), line_color=VERM, line_dash="dot")
        fig.update_layout(xaxis_title="% de beneficiários (ordenados por custo)",
                          yaxis_title="% acumulado do sinistro")
        st.plotly_chart(cfg_plot(fig, 380, "Concentração de custo (curva de Lorenz)"), use_container_width=True)
        if marcos:
            st.caption(f"top 5% = {marcos['top_5']:.0f}% · top 10% = {marcos['top_10']:.0f}% "
                       f"· top 20% = {marcos['top_20']:.0f}% do custo")
    with cb:
        te = data.custo_por_tipo_evento(F)
        te["cat"] = te.tipo_evento.isin(["Cirurgia", "Internação"]).map(
            {True: "Catastrófico", False: "Demais"})
        fig = px.bar(te.sort_values("custo"), x="custo", y="tipo_evento", orientation="h",
                     color="cat", color_discrete_map={"Catastrófico": VERM, "Demais": AZUL},
                     text=te.sort_values("custo").share.map(lambda v: f"{v:.0%}"))
        fig.update_layout(xaxis_title="Custo (R$)", yaxis_title="", legend_title="")
        st.plotly_chart(cfg_plot(fig, 380, "Custo por tipo de evento"), use_container_width=True)

    sm = data.surto_mensal(F)
    fig = px.area(sm, x="ano_mes", y="sinistro", markers=True)
    fig.update_traces(line_color=VERM, fillcolor="rgba(192,57,43,0.12)")
    fig.update_layout(xaxis_title="", yaxis_title="Sinistro mensal (R$)")
    st.plotly_chart(cfg_plot(fig, 320, "Tendência mensal do sinistro (surto de utilização)"),
                    use_container_width=True)

    ss = data.sinistralidade_por_setor(F)
    if len(ss):
        carteira = ss.sinistro.sum() / ss.receita.sum()
        fig = px.bar(ss.sort_values("sinistralidade"), x="sinistralidade", y="setor",
                     orientation="h", color_discrete_sequence=[AZUL],
                     hover_data=["empresas"])
        fig.add_vline(x=carteira, line_color=VERM, line_dash="dash",
                      annotation_text=f"carteira = {carteira:.0%}")
        fig.update_layout(xaxis_tickformat=".0%", xaxis_title="Sinistralidade 12m", yaxis_title="")
        st.plotly_chart(cfg_plot(fig, 360, "Sinistralidade por setor"), use_container_width=True)

# ------------------------------------------------------------------ Tab 5: Coortes
with t5:
    st.caption("Como é o uso nas semanas após a adesão — custo por vida normalizado "
               "pela exposição (vidas que já atingiram cada semana de casa).")
    cur = data.coorte_curva(F)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=cur.semana, y=cur.custo_por_vida, name="Custo por vida (R$)", marker_color=AZUL)
    fig.add_scatter(x=cur.semana, y=cur.eventos_por_1000, name="Eventos / 1.000 vidas",
                    mode="lines", line=dict(color=VERM, width=2), secondary_y=True)
    fig.add_vrect(x0=-0.5, x1=3.5, fillcolor=VERM, opacity=0.06, line_width=0,
                  annotation_text="onboarding (0–4 sem.)", annotation_position="top left")
    fig.update_xaxes(title_text="Semanas desde a adesão")
    fig.update_yaxes(title_text="Custo por vida (R$)", secondary_y=False)
    fig.update_yaxes(title_text="Eventos / 1.000", secondary_y=True, gridcolor="rgba(0,0,0,0)")
    st.plotly_chart(cfg_plot(fig, 430, "Curva de utilização pós-adesão"), use_container_width=True)
    pico = cur.loc[cur.custo_por_vida.idxmax()]
    st.info(f"Pico na semana {int(pico.semana)}: {brl(pico.custo_por_vida)} por vida. "
            "Custo/vida-semana mais alto logo após a adesão sugere demanda represada no onboarding.")

    sec("Coorte por mês de adesão × meses de casa", "Custo por vida (R$).")
    mat = data.coorte_heatmap(F)
    fig2 = px.imshow(mat, aspect="auto", color_continuous_scale=ESCALA_SEQ,
                     labels=dict(x="Meses desde a adesão", y="Coorte (mês de adesão)", color="R$/vida"))
    st.plotly_chart(cfg_plot(fig2, 520), use_container_width=True)

# ------------------------------------------------------------------ Tab 6: RFM
with t6:
    st.caption("RFM de beneficiários — Recência (semanas desde o último evento), "
               "Frequência (nº de eventos) e Monetário (custo total). Segmenta quem priorizar.")
    res = data.rfm_resumo(F)
    g = data.rfm(F)
    c1, c2 = st.columns([2, 3])
    with c1:
        fig = px.bar(res.sort_values("custo_total"), x="custo_total", y="segmento", orientation="h",
                     color="segmento", color_discrete_map=SEG_CORES,
                     text=res.sort_values("custo_total").custo_share.map(lambda v: f"{v:.0%}"))
        fig.update_layout(showlegend=False, xaxis_title="Custo total (R$)", yaxis_title="")
        st.plotly_chart(cfg_plot(fig, 400, "Custo por segmento RFM"), use_container_width=True)
    with c2:
        fig2 = px.scatter(g, x="frequencia", y="monetario", color="segmento",
                          color_discrete_map=SEG_CORES, size="frequencia",
                          hover_data=["recencia_sem", "faixa_etaria", "setor"], log_y=True)
        fig2.update_layout(xaxis_title="Frequência (eventos)", yaxis_title="Monetário (R$, log)",
                           legend_title="")
        st.plotly_chart(cfg_plot(fig2, 400, "Frequência × custo por beneficiário"), use_container_width=True)

    res_view = res.assign(custo_share_pct=res.custo_share * 100)[
        ["segmento", "beneficiarios", "custo_total", "custo_share_pct", "freq_media", "recencia_media"]]
    st.dataframe(res_view, hide_index=True, use_container_width=True,
                 column_config={"segmento": "Segmento", "beneficiarios": "Beneficiários",
                                "custo_total": COL_BRL("Custo total"),
                                "custo_share_pct": st.column_config.NumberColumn("% do custo", format="%.0f%%"),
                                "freq_media": st.column_config.NumberColumn("Freq. média", format="%.1f"),
                                "recencia_media": st.column_config.NumberColumn("Recência média (sem.)", format="%.1f")})

    sec("Beneficiários de alto custo ativo", "Prioridade de gestão de caso.")
    alvo_seg = "Alto custo ativo (gestao de caso)"
    prio = g[g.segmento == alvo_seg][["beneficiario_id", "recencia_sem", "frequencia",
                                      "monetario", "faixa_etaria", "setor", "porte"]]
    st.dataframe(prio, hide_index=True, use_container_width=True,
                 column_config={"beneficiario_id": "Beneficiário", "recencia_sem": "Recência (sem.)",
                                "frequencia": "Frequência", "monetario": COL_BRL("Custo total"),
                                "faixa_etaria": "Faixa etária", "setor": "Setor", "porte": "Porte"})
    st.download_button("Baixar alto custo ativo (CSV)", prio.to_csv(index=False).encode(),
                       "alto_custo_ativo.csv", "text/csv")
