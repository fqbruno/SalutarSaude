"""
Gera um PDF com os "prints" do dashboard (evidencia da Parte 3), sem precisar rodar
o Streamlit. Reutiliza dashboard/data.py.

    python -m dashboard.gerar_pdf   ->  entregaveis/dashboard_prints.pdf
"""
from __future__ import annotations
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from pipeline import config
from dashboard import data

AZUL, VERM = "#1f4e79", "#b03a2e"
OUT = os.path.join(config.ROOT, "entregaveis", "dashboard_prints.pdf")
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


F = data.Filtro(meses=12)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    k = data.kpis(F)
    with PdfPages(OUT) as pdf:
        # ---- Pagina 1: capa + KPIs + vendas ----
        fig = plt.figure(figsize=(11.7, 8.3))  # A4 paisagem
        fig.suptitle("Salutar Saude — Painel Executivo  ·  ref. 30/06/2025",
                     fontsize=14, weight="bold", y=0.98)
        # KPIs como texto
        kpi_txt = (f"Sinistralidade 12m: {k['sinistralidade_12m']:.1%}     "
                   f"Empresas em risco: {k['empresas_risco']}     "
                   f"Contratos 12m: {k['contratos_periodo']}     "
                   f"Receita anual em risco: R$ {k['risco_anual_expira']/1e6:.1f} mi")
        fig.text(0.5, 0.925, kpi_txt, ha="center", fontsize=10, color=AZUL)

        ax1 = fig.add_axes([0.08, 0.55, 0.84, 0.32])
        vm = data.vendas_por_mes(F)
        ax1.bar(vm.ano_mes, vm.contratos, color=AZUL, label="contratos")
        axb = ax1.twinx(); axb.plot(vm.ano_mes, vm.vidas, color=VERM, marker="o", ms=3, label="vidas")
        ax1.set_title("1 · Vendas por mes — contratos e vidas"); ax1.set_ylabel("contratos"); axb.set_ylabel("vidas")
        ax1.set_xticks(vm.ano_mes[::2]); ax1.tick_params(axis="x", rotation=45); ax1.grid(alpha=.2)

        ax2 = fig.add_axes([0.08, 0.08, 0.4, 0.36])
        cor = data.corretores(F).head(10)
        ax2.barh(cor.corretor_nome[::-1], cor.valor_vendido[::-1] / 1e3, color=AZUL)
        ax2.set_title("2 · Corretores — valor vendido 12m (R$ mil)"); ax2.grid(alpha=.2)

        ax3 = fig.add_axes([0.56, 0.08, 0.36, 0.36])
        op = (data.distribuicao(F).groupby("operadora_nome").premio_mensal.sum()
              .reset_index().sort_values("premio_mensal", ascending=False))
        ax3.pie(op.premio_mensal, labels=op.operadora_nome, autopct="%1.0f%%", textprops={"fontsize": 7})
        ax3.set_title("3 · Participacao por operadora (premio 12m)")
        pdf.savefig(fig); plt.close(fig)

        # ---- Pagina 2: risco ----
        fig = plt.figure(figsize=(11.7, 8.3))
        fig.suptitle("Painel de risco / sinistralidade", fontsize=14, weight="bold", y=0.98)
        ax4 = fig.add_axes([0.08, 0.45, 0.84, 0.42])
        s = data.sinistralidade(F).head(15)
        cores = [VERM if r else AZUL for r in s.flag_risco]
        ax4.bar(s.empresa_nome, s.sinistralidade_12m * 100, color=cores)
        ax4.axhline(s.limiar_risco.iloc[0] * 100, color="k", ls="--", lw=1, label="limiar P75")
        ax4.set_title("4 · Sinistralidade 12m por empresa (vermelho = acima do limiar)")
        ax4.set_ylabel("%"); ax4.tick_params(axis="x", rotation=60); ax4.legend(); ax4.grid(alpha=.2)

        ax5 = fig.add_axes([0.08, 0.06, 0.84, 0.28]); ax5.axis("off")
        exp = data.contratos_a_expirar(F)[["contrato_id", "empresa_nome", "vigencia_fim",
                                           "num_vidas", "valor_mensal", "valor_anual"]].copy()
        exp["valor_mensal"] = exp["valor_mensal"].map(lambda v: f"R$ {v:,.0f}")
        exp["valor_anual"] = exp["valor_anual"].map(lambda v: f"R$ {v:,.0f}")
        exp["vigencia_fim"] = exp["vigencia_fim"].dt.strftime("%d/%m/%Y")
        tab = ax5.table(cellText=exp.values, colLabels=exp.columns, loc="center", cellLoc="center")
        tab.auto_set_font_size(False); tab.set_fontsize(8); tab.scale(1, 1.4)
        ax5.set_title("Contratos a expirar nos proximos 30 dias — receita em risco", fontsize=10)
        pdf.savefig(fig); plt.close(fig)

        # ---- Pagina 3: coortes + RFM ----
        fig = plt.figure(figsize=(11.7, 8.3))
        fig.suptitle("Coortes de uso e segmentacao RFM", fontsize=14, weight="bold", y=0.98)
        ax6 = fig.add_axes([0.08, 0.56, 0.84, 0.34])
        cur = data.coorte_curva(F)
        ax6.bar(cur.semana, cur.custo_por_vida, color=AZUL, label="Custo/vida (R$)")
        axr = ax6.twinx(); axr.plot(cur.semana, cur.eventos_por_1000, color=VERM, lw=1.5, label="Eventos/1.000")
        ax6.axvspan(-0.5, 3.5, color=VERM, alpha=0.06)
        ax6.set_title("5 · Utilizacao pos-adesao (custo por vida por semana de casa)")
        ax6.set_xlabel("Semanas desde a adesao"); ax6.set_ylabel("R$/vida"); axr.set_ylabel("Eventos/1.000")
        ax6.grid(alpha=.2)

        ax7 = fig.add_axes([0.08, 0.08, 0.84, 0.36])
        res = data.rfm_resumo(F).sort_values("custo_total")
        ax7.barh(res.segmento, res.custo_total / 1e6, color=AZUL)
        for i, (_, r) in enumerate(res.iterrows()):
            ax7.text(r.custo_total / 1e6 + 0.3, i, f"{r.custo_share:.0%} ({int(r.beneficiarios)})", va="center", fontsize=8)
        ax7.set_title("6 · Custo por segmento RFM  (% do custo e nº de beneficiarios)")
        ax7.set_xlabel("Custo total (R$ milhoes)"); ax7.grid(alpha=.2)
        pdf.savefig(fig); plt.close(fig)

    print("PDF gerado:", OUT)


if __name__ == "__main__":
    main()
