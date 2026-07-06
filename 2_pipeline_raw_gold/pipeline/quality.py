"""
Gate de qualidade da ingestao (RAW -> Bronze) — pandas.

Filosofia: nao subir dataset inconsistente para a Bronze. Cada fonte passa por um
conjunto de expectations; se uma expectation critica falha, o gate bloqueia a carga
e dispara alerta. Expectations 'aviso' apenas notificam.

Cobre as categorias do enunciado 1.4: schema/formato, unicidade, nao-nulo,
integridade referencial, ranges e freshness.
"""
from __future__ import annotations
from dataclasses import dataclass
import pandas as pd

from .alerts import Notifier


@dataclass
class ResultadoCheck:
    nome: str
    critico: bool
    passou: bool
    detalhe: str


class GateQualidade:
    def __init__(self, notifier: Notifier | None = None):
        self.notifier = notifier or Notifier(canais=["log"])
        self.resultados: list[ResultadoCheck] = []

    def _add(self, nome, critico, passou, detalhe=""):
        r = ResultadoCheck(nome, critico, bool(passou), detalhe)
        self.resultados.append(r)
        if not passou:
            self.notifier.alerta("ERRO" if critico else "AVISO", f"Qualidade: {nome}", detalhe)
        return r

    # --- expectations ---------------------------------------------------------
    def esperar_colunas(self, df, fonte, colunas):
        faltando = [c for c in colunas if c not in df.columns]
        self._add(f"schema[{fonte}]", True, not faltando,
                  f"colunas faltando: {faltando}" if faltando else "schema ok")

    def esperar_min_linhas(self, df, fonte, minimo):
        n = len(df)
        self._add(f"min_linhas[{fonte}]", True, n >= minimo, f"{n} linhas (min {minimo})")

    def esperar_pk_unica(self, df, fonte, pk):
        # AVISO: contratos/empresas tem 1 duplicata legitima tratada na Silver
        d = int(df[pk].duplicated().sum())
        self._add(f"pk_unica[{fonte}]", False, d == 0, f"{d} duplicata(s) de {pk}")

    def esperar_nao_nulo(self, df, fonte, coluna, critico=True):
        s = df[coluna]
        n = int((s.isna() | (s.astype(str).str.strip() == "")).sum())
        self._add(f"nao_nulo[{fonte}.{coluna}]", critico, n == 0, f"{n} nulos")

    def esperar_range(self, df, fonte, coluna, lo, hi, parser=None):
        vals = df[coluna].map(parser) if parser else pd.to_numeric(df[coluna], errors="coerce")
        vals = vals.dropna()
        n = int(((vals < lo) | (vals > hi)).sum())
        self._add(f"range[{fonte}.{coluna}]", False, n == 0, f"{n} fora de [{lo}, {hi}]")

    def esperar_integridade(self, df, fk, ref_df, ref_pk, fonte):
        # AVISO: orfaos vao para quarentena na Silver
        orfaos = int((~df[fk].isin(set(ref_df[ref_pk]))).sum())
        self._add(f"fk[{fonte}.{fk}]", False, orfaos == 0, f"{orfaos} orfaos")

    def esperar_freshness(self, fonte, coluna, datas, data_ref):
        """Nenhum registro deveria ser posterior a data de referencia do case."""
        n = int(sum(1 for d in datas if d is not None and d > data_ref))
        self._add(f"freshness[{fonte}.{coluna}]", False, n == 0,
                  f"{n} registros posteriores a {data_ref}")

    # --- veredito -------------------------------------------------------------
    @property
    def aprovado(self) -> bool:
        return all(r.passou for r in self.resultados if r.critico)

    def resumo(self) -> str:
        linhas = [f"  [{'OK ' if r.passou else 'X  '}]"
                  f"{'*' if r.critico else ' '} {r.nome}: {r.detalhe}"
                  for r in self.resultados]
        return f"Gate de qualidade: {'APROVADO' if self.aprovado else 'BLOQUEADO'}\n" + "\n".join(linhas)
