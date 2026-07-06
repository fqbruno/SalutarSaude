# Case Salutar Saúde — Como rodar e principais suposições

Data de referência do case: **30/06/2025**. Stack: **pandas** (pipeline), **DuckDB**
(SQL analítico) e **Streamlit + Plotly** (dashboard). Sem JVM nem cluster.

## Como rodar / reproduzir

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # pandas, numpy, pyarrow

# 1) Verificação independente — recomputa do RAW e trava os números-alvo
python tests/verify_reference.py --assert

# 2) Pipeline RAW -> Bronze -> Silver -> Gold (com gate de qualidade)
python -m pipeline.run_pipeline
python -m tests.validate_buckets           # valida os buckets materializados

# 3) Consultas SQL analíticas (Parte 2.1)
pip install duckdb
python -m analysis.run_analysis            # imprime e salva os resultados

# 4) Insights e dashboard
python -m analysis.deep_dive               # figuras da análise
python -m report.gerar_relatorio           # relatório executivo (HTML)
pip install streamlit plotly
streamlit run dashboard/app.py             # dashboard interativo
```

> **Por que pandas.** Para o volume deste case (dezenas de milhares de linhas), pandas é a
> forma mais simples e reproduzível — um comando, sem Java. Engines distribuídas (Spark)
> seriam preciosismo; a modelagem medalhão e as regras são portáveis quando o volume exigir.
> Em macOS com Python 3.14, se o Streamlit reclamar, use um venv em Python 3.11/3.12.

## Principais suposições

- **`valor_mensal` é o prêmio TOTAL do contrato** (não por vida).
- **Beneficiários são uma amostra** (~3,6% das vidas declaradas); usados só para
  utilização/demografia, nunca como total de cobertura.
- **Sinistralidade** = sinistro ÷ prêmio ganho pro-rata por mês vigente (contratos parciais
  entram só nos meses vigentes); sem reescalar a amostra. Aggregado histórico ≈ 48%, 12m ≈ 71%.
- **Quarentena:** 15 eventos órfãos (beneficiário inexistente) + 341 eventos posteriores a
  30/06/2025 ficam fora dos cálculos.
- **Duplicatas removidas:** `contrato_id = 4` e `empresa_id = 8`.
- **Limiar de risco** de sinistralidade: quartil superior (P75) da carteira, parametrizável.
- **Campos com padrão sintético** (especialidade quase uniforme; coparticipação com efeito
  invertido) não foram interpretados como causais.

Detalhamento completo das decisões em `DECISOES.md` (raiz do repositório).
