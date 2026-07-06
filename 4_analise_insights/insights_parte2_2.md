# Parte 2.2 — Deep dive: quem são os usuários e onde atuar

**Salutar Saúde · Time de Dados · Data de referência 30/06/2025**

Análise sobre 6.109 eventos de utilização válidos (R$ 113,9 mi em sinistros), após
exclusão de órfãos e eventos pós-referência. Evidências em `analysis/figuras/`.

## Sumário executivo

A carteira está deteriorando: a sinistralidade dos últimos 12 meses é **70,6%**, contra
**48,2%** de toda a história, puxada por um **surto de utilização que dobrou em seis meses**.
O custo é altamente concentrado — **97% vem de cirurgias e internações** e **20% dos
beneficiários respondem por 60% do sinistro** — e um **quartil de empresas opera com
sinistro acima do prêmio** (perda técnica combinada de R$ 12,6 mi em 12 meses). A alavanca
não é o pronto-socorro (apenas 1% do custo), e sim a **gestão de casos catastróficos** e a
**reprecificação/atuação no grupo de empresas de maior risco**.

## 1. Como se distribui o custo (high-cost claimants)

O custo é concentrado, mas não trivialmente Pareto: o **top 1%** dos beneficiários
concentra 9,8% do sinistro, o **top 5%** concentra 28%, o **top 10%** 41% e o **top 20%
chega a 60%** (fig. `01_concentracao_custo.png`). O que caracteriza o grupo de alto custo
**não é demografia** — idade média 42,6 vs 40,3 anos e distribuição de sexo semelhante ao
restante. O traço definidor é ter passado por um **evento catastrófico** (cirurgia ou
internação), não idade, sexo ou especialidade. Concluir o contrário seria espúrio.

## 2. O que puxa o custo: eventos catastróficos, não o pronto-socorro

**Cirurgia (64%) e Internação (33%) somam 97% do custo** (R$ 110,1 mi); ticket médio de
R$ 77 mil por cirurgia e R$ 41 mil por internação (fig. `02_custo_por_tipo_evento.png`).
Consultas, exames, terapia e **pronto-socorro juntos são ~4%**. O PS custa R$ 1,2 mi (1,1%);
mesmo os 40 beneficiários com 3+ idas ao PS somam apenas R$ 178 mil. **A hipótese de "PS
evitável" tem impacto financeiro marginal nesta base** — o dinheiro está no bloco cirúrgico
e na internação. Dos 911 beneficiários com evento catastrófico, **454 tiveram dois ou mais**,
o que sugere espaço real para gestão de caso e coordenação de cuidado.

## 3. Deterioração: o surto de utilização

O sinistro mensal saltou de ~R$ 5,5 mi/mês (2º semestre de 2024) para ~R$ 10,9 mi/mês
(1º semestre de 2025), **+100% em seis meses** (fig. `03_surto_sinistro_mensal.png`). É por
isso que a janela de 12 meses (70,6%) roda bem acima do histórico (48%). Se a tendência
persistir, a sinistralidade rompe 100% (prejuízo técnico) dentro do horizonte de um ano —
um alerta de subscrição que exige monitoramento mensal.

## 4. Segmentação de risco

Por **setor**, Serviços Financeiros (98%), Educação (94%) e Agronegócio (88%) rodam bem
acima da carteira; Saúde (57%) e Tecnologia (59%) abaixo (fig. `04_sinistralidade_por_setor.png`).
Por **porte**, as empresas **Médias** destoam (94,7% de sinistralidade) frente a Grandes
(64,5%) e Pequenas (65,4%). No nível empresa, **10 clientes estão sinalizados** (quartil
superior); as cinco maiores perdas absolutas — T20, G07, U21, I35, E31 — concentram o risco
(fig. `05_empresas_em_risco.png`).

## 5. Notas de rigor (limites da análise)

Três padrões sugerem geração sintética e foram deliberadamente **não** interpretados como
causais: (a) o custo é quase **uniforme entre especialidades** (~10% cada), então
"especialidade" não é driver; (b) planos **com coparticipação** apresentam custo/vida
*maior* (R$ 2.863 vs R$ 2.371), o inverso do efeito dissuasório esperado — provável artefato,
não evidência de que coparticipação eleva custo; (c) beneficiários são **amostra** (~3,6% das
vidas), então análises por vida são indicativas. Os sinais robustos são concentração por
tipo de evento, concentração por claimant e sinistralidade por segmento/empresa.

## 6. Onde atuar — recomendações priorizadas

**1. Gestão de casos catastróficos (maior alavanca).** Programa de autorização prévia,
segunda opinião cirúrgica e navegação de cuidado para os ~911 beneficiários com eventos
catastróficos (prioridade aos 454 recorrentes). *Impacto:* base de R$ 110 mi/ano; redução de
5–10% equivale a **R$ 5,5–11 mi/ano**. *Como medir:* custo catastrófico PMPM e taxa de
cirurgias eletivas por 1.000 vidas, com grupo de comparação.

**2. Atuar no quartil de empresas em risco.** Reprecificação na renovação e planos de saúde
dirigidos para as 10 empresas sinalizadas — perda técnica combinada de **R$ 12,6 mi/12m**.
*Impacto:* trazer as cinco piores ao ponto de equilíbrio recupera ~R$ 7,8 mi/ano. *Como medir:*
sinistralidade 12m por empresa (tabela Gold), acompanhada mensalmente.

**3. Conter o surto (subscrição).** Instituir monitoramento mensal da sinistralidade
(`gold_sinistralidade_mensal_empresa`) com gatilho de revisão quando a média móvel de 3 meses
superar 75%. *Impacto:* evita que a carteira ultrapasse 100% de sinistralidade. *Como medir:*
tendência da sinistralidade agregada e nº de empresas acima do limiar.

**4. Focar o segmento Médias / setores quentes.** Direcionar programas de saúde e revisão de
desenho de plano às empresas Médias e aos setores Serviços Financeiros, Educação e Agronegócio.
*Como medir:* sinistralidade por porte e setor, antes/depois da intervenção.
