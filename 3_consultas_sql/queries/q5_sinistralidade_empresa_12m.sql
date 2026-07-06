-- ============================================================================
-- Q5 — Sinistralidade por empresa nos ultimos 12 meses, sinalizando as empresas
--      acima de um limiar de risco (justificado abaixo)
-- ----------------------------------------------------------------------------
-- Consome a tabela-modelo gold_sinistralidade_empresa_12m (janela Jul/2024..Jun/2025):
--   sinistralidade_12m = sinistro_12m / receita_12m
--   receita  = premio ganho pro-rata por mes vigente (contratos parciais incluidos)
--   sinistro = eventos validos (sem orfaos nem pos-referencia), via benef->empresa
--
-- LIMIAR (D5): relativo — quartil superior (P75) da sinistralidade da carteira,
-- parametrizavel por empresa em config.SINISTRALIDADE_*. Justificativa: a carteira
-- roda a 70,6% de sinistralidade nos ultimos 12m (bem acima dos 48% historicos,
-- por forte tendencia de alta da utilizacao). Um limiar ABSOLUTO fixo (ex.: 75%)
-- marcaria quase todo mundo; o P75 isola de forma consistente o quartil de pior
-- desempenho relativo — as empresas onde a acao traz maior retorno. Neste recorte
-- o P75 cai em ~121,7%, ou seja, as sinalizadas tambem tem sinistro > premio.
-- ============================================================================
SELECT
    empresa_nome,
    setor,
    porte,
    uf,
    ROUND(sinistralidade_12m, 4)  AS sinistralidade_12m,
    ROUND(receita_12m, 2)         AS receita_12m,
    ROUND(sinistro_12m, 2)        AS sinistro_12m,
    ROUND(limiar_risco, 4)        AS limiar_risco,
    metodo_limiar,
    flag_risco
FROM gold_sinistralidade_empresa_12m
ORDER BY sinistralidade_12m DESC;
