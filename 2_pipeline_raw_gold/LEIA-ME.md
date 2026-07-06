# Pipeline RAW → Gold + notas de qualidade

Datalake **medalhão** em pastas, processado com **pandas** (`pandas_engine.py`): um comando,
sem JVM. Buckets em Parquet (ou CSV, se faltar pyarrow).

## Camadas

- **Bronze** — ingestão validada + tipagem leve + estrutura SCD Type 2 (`valid_from`,
  `valid_to`, `is_current`). O **gate de qualidade** (`quality.py`) roda antes de materializar:
  se um teste crítico (schema, PK nula, mínimo de linhas, `num_vidas` nulo) falha, **nada sobe**
  e um alerta é disparado (`alerts.py`, protótipo).
- **Silver** — tabelas relacionais limpas: datas/moeda/UF/sexo padronizados, flags booleanas,
  deduplicação (`contrato_id 4`, `empresa_id 8`), imputação de `valor_mensal` nulo, e
  **quarentena** de utilização (órfãos + eventos pós-referência).
- **Gold** — 6 dimensões, `fato_vendas` (grão contrato) e `fato_utilizacao` (grão evento),
  mais as tabelas-modelo `gold_sinistralidade_mensal_empresa` e `_empresa_12m`.

## Testes de qualidade cobertos (Parte 1.4)

Schema/formato, volume mínimo, unicidade (PK), não-nulo, integridade referencial (FK),
**ranges** (`valor_sinistro`) e freshness (nenhum evento posterior à data de referência).
Ver `quality.py` e os harnesses em `tests/`.

## Rodar

```bash
python -m pipeline.run_pipeline          # RAW -> Bronze -> Silver -> Gold (+ gate)
python -m tests.validate_buckets         # valida os buckets
```

`config.py` centraliza data de referência, caminhos e parâmetros (limiar de risco etc.).
