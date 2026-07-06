-- ============================================================================
-- Q2 — Empresas com maior valor total contratado (premio mensal) nos ultimos 6 meses
-- ----------------------------------------------------------------------------
-- Janela: data_venda em (hoje-6M, hoje] -> Jan/2025..Jun/2025.
-- "Valor total contratado (premio mensal)" = soma do valor_mensal dos contratos
-- vendidos no periodo, por empresa. Traz setor/porte/uf para leitura de negocio.
-- ============================================================================
WITH ref AS (SELECT DATE '2025-06-30' AS hoje)
SELECT
    e.empresa_nome,
    e.setor,
    e.porte,
    e.uf,
    ROUND(SUM(v.valor_mensal), 2)   AS premio_mensal_total,
    COUNT(*)                        AS n_contratos,
    SUM(v.num_vidas)                AS vidas
FROM fato_vendas v
JOIN dim_empresa e USING (empresa_id)
CROSS JOIN ref
WHERE v.data_venda >  ref.hoje - INTERVAL 6 MONTH
  AND v.data_venda <= ref.hoje
GROUP BY e.empresa_nome, e.setor, e.porte, e.uf
ORDER BY premio_mensal_total DESC
LIMIT 10;
