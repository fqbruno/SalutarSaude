# Relato de uso de IA — Case Salutar Saúde

**Time de Dados · Analista de Dados**

## Ferramentas e onde usei

Usei o **Claude (via Cowork)** como par de trabalho ao longo de todo o case, sempre
decidindo eu o que delegar e validando os resultados. As frentes: perfilagem e
diagnóstico de qualidade dos dados; decisões de modelagem dimensional; escrita do
pipeline (PySpark) e do motor espelho em pandas; as consultas SQL (DuckDB); a análise
de insights e os gráficos; o dashboard (Streamlit/Plotly); e a documentação. Os dados do
case são sintéticos e todo o processamento rodou localmente — não expus dados de saúde
reais a ferramentas externas.

## Onde a IA acelerou ou elevou a qualidade

Ganhei tempo real na **perfilagem inicial**: em poucos minutos mapeei os três formatos de
data misturados, os três formatos monetários, o `status` em seis grafias, a UF por extenso
vs. sigla, os 15 eventos órfãos e os 341 eventos posteriores à data de referência. Também
acelerou o **scaffolding** do pipeline e do repositório, a geração dos gráficos e a
construção de um **harness de verificação em pandas** que recalcula os números de forma
independente do pipeline — o que virou meu teste de aceitação.

## Onde a IA errou e a validação foi decisiva

Três episódios que exigiram minha correção:

1. **Duplicata de empresa não detectada.** O primeiro corte da sinistralidade fechou em
   47,6%, mas o harness independente dava 48,2%. Só reconciliando essa diferença de 0,6 pp
   descobrimos que `empresa_id = 8` estava duplicado no RAW e inflava o join. A lição:
   sempre reconciliar agregados por dois caminhos — a IA não "vê" o bug sozinha.

2. **Sinistralidade aparentemente absurda (Q5).** A janela de 12 meses trouxe empresas com
   1218% de sinistralidade. Em vez de aceitar ou "consertar" às cegas, investiguei a
   integridade referencial (sinistro↔empresa: zero divergências) e confirmei que era um
   **sinal real** de deterioração da carteira, não um bug. A IA ajudou a testar a hipótese,
   mas a decisão de não maquiar o número foi minha.

3. **Escolha de stack vs. ambiente.** A IA propôs DuckDB e depois PySpark; ambos esbarraram
   em restrições de ambiente. Mantivemos o PySpark como entrega e criamos um motor em pandas
   para garantir reprodutibilidade. Reforça que a sugestão da IA precisa ser confrontada com
   o runtime concreto.

Também vigiei a **tendência de sobre-engenharia** (SCD2, alertas) para não inflar o núcleo,
e o **rigor sobre dado sintético**: especialidade quase uniforme e coparticipação com efeito
invertido foram sinalizados como artefatos, e não interpretados como causais.

## Uma interação especialmente útil

O melhor uso foi **começar por uma entrevista de requisitos** ("me interrogue sobre a
demanda") antes de escrever qualquer código. Isso expôs, logo no início, o conflito da data
de referência (2025 vs 2026), o fato de `num_vidas` (contrato) divergir da amostra de
beneficiários, e as premissas da sinistralidade (janela, o que entra em receita/sinistro,
contratos parciais). Resolver a ambiguidade antes de codar evitou retrabalho e deixou as
suposições explícitas — exatamente o que o case valoriza.

## O que eu automatizaria com IA

Automatizaria a **validação da ingestão** e um **briefing mensal de sinistralidade**. O
protótipo já está no repositório (`pipeline/quality.py` + `pipeline/alerts.py`): um job
agendado roda o gate de qualidade (schema, nulos, ranges, integridade, *freshness*); se
aprovar, atualiza a camada Gold; em seguida, um modelo gera um resumo em linguagem natural a
partir de `gold_sinistralidade_mensal_empresa` — destacando empresas que cruzaram o limiar e
a variação do mês — e posta no Slack/e-mail para o time comercial e de saúde. Assim a IA cuida
do trabalho repetitivo (checagem + redação do status), e o time foca na decisão de onde atuar.
