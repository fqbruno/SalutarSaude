-- ============================================================================
-- Q1 — Planos mais vendidos nos ultimos 12 meses
--      (por nº de contratos e por vidas cobertas)
-- ----------------------------------------------------------------------------
-- Janela: data_venda em (hoje-12M, hoje], hoje = 30/06/2025  -> Jul/2024..Jun/2025.
-- "Venda" = evento no momento data_venda, todos os status (D8). Vidas cobertas =
-- num_vidas do contrato (vidas contratadas, D2), nao a amostra de beneficiarios.
-- Ordena por nº de contratos e desempata por vidas.
-- ============================================================================
WITH ref AS (SELECT DATE '2025-06-30' AS hoje)
SELECT
    p.plano_nome,
    o.operadora_nome                      AS operadora,
    p.segmentacao,
    COUNT(*)                              AS n_contratos,
    SUM(v.num_vidas)                      AS vidas_cobertas,
    ROUND(SUM(v.valor_mensal), 2)         AS premio_mensal_total
FROM fato_vendas v
JOIN dim_plano     p USING (plano_id)
JOIN dim_operadora o USING (operadora_id)
CROSS JOIN ref
WHERE v.data_venda >  ref.hoje - INTERVAL 12 MONTH
  AND v.data_venda <= ref.hoje
GROUP BY p.plano_nome, o.operadora_nome, p.segmentacao
ORDER BY n_contratos DESC, vidas_cobertas DESC
LIMIT 10;
