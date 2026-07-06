"""
Configuracao central do pipeline — Case Salutar Saude.

Concentra caminhos do datalake (buckets em pastas), a data de referencia do case
e os parametros de negocio/qualidade. Nenhuma regra fica espalhada no codigo.
"""
from __future__ import annotations
import os
import datetime

# --- Data de referencia do case (D1) -----------------------------------------
DATA_REFERENCIA = datetime.date(2025, 6, 30)  # "hoje" ancorando todas as janelas

# --- Caminhos: datalake medalhao emulado em pastas ----------------------------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "dados")
LAKE_DIR = os.path.join(ROOT, "datalake")
BRONZE_DIR = os.path.join(LAKE_DIR, "bronze")
SILVER_DIR = os.path.join(LAKE_DIR, "silver")
GOLD_DIR = os.path.join(LAKE_DIR, "gold")
QUARANTINE_DIR = os.path.join(LAKE_DIR, "_quarentena")

# Formato de escrita nos buckets (parquet nativo do Spark; nao exige libs extras)
LAKE_FORMAT = "parquet"

# --- Fontes RAW: arquivo -> (nome logico, chave primaria) ---------------------
RAW_SOURCES = {
    "operadoras":   ("raw_operadoras.csv",   "operadora_id"),
    "planos":       ("raw_planos.csv",       "plano_id"),
    "corretores":   ("raw_corretores.csv",   "corretor_id"),
    "empresas":     ("raw_empresas.csv",     "empresa_id"),
    "contratos":    ("raw_contratos.csv",    "contrato_id"),
    "beneficiarios":("raw_beneficiarios.csv","beneficiario_id"),
    "utilizacao":   ("raw_utilizacao.csv",   "evento_id"),
}

# --- Parametros de negocio (Gold) ---------------------------------------------
# D5 — limiar de risco de sinistralidade: relativo (top quartil) por padrao,
# parametrizavel por empresa via override.
SINISTRALIDADE_METODO_LIMIAR = "quartil_superior"   # {quartil_superior|top_decil|absoluto}
SINISTRALIDADE_LIMIAR_ABSOLUTO = 0.75               # usado se metodo == absoluto
SINISTRALIDADE_LIMIAR_OVERRIDE: dict[str, float] = {}  # {empresa_id: limiar}

# D6 — janela do trimestre corrente para performance de corretores
# D7 — valor em risco exposto em mensal e anualizado (fator 12)
ANUALIZACAO_FATOR = 12

# --- Expectations do gate de qualidade (numeros travados pelo harness) --------
# Ver tests/verify_reference.py — recomputa de forma independente.
EXPECTATIONS = {
    "raw_min_rows": {
        "operadoras": 5, "planos": 20, "corretores": 20, "empresas": 30,
        "contratos": 100, "beneficiarios": 1000, "utilizacao": 5000,
    },
    "valor_sinistro_min": 0.0,       # sem negativos/zeros esperados
    "valor_sinistro_max": 1_000_000, # range sanity
    "sinistralidade_agregada_esperada": 0.482,
    "sinistralidade_tolerancia": 0.02,
}
