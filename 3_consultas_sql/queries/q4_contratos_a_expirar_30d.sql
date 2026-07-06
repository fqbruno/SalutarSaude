-- ============================================================================
-- Q4 — Contratos a expirar nos proximos 30 dias, com o valor em risco de cada um
-- ----------------------------------------------------------------------------
-- Janela: vigencia_fim em (hoje, hoje+30] -> 01/07/2025..30/07/2025.
-- Valor em risco exposto em duas bases (D7): mensal (valor_mensal) e anualizado
-- (valor_anual = valor_mensal x 12) — a receita anual perdida se nao houver renovacao.
-- Ordenado por data de expiracao (urgencia de acao comercial).
-- ============================================================================
WITH ref AS (SELECT DATE '2025-06-30' AS hoje)
SELECT
    v.contrato_id,
    e.empresa_nome,
    p.plano_nome,
    c.corretor_nome,
    v.status,
    v.vigencia_fim,
    v.num_vidas,
    ROUND(v.valor_mensal, 2)  AS risco_mensal,
    ROUND(v.valor_anual, 2)   AS risco_anualizado
FROM fato_vendas v
JOIN dim_empresa  e USING (empresa_id)
JOIN dim_plano    p USING (plano_id)
JOIN dim_corretor c USING (corretor_id)
CROSS JOIN ref
WHERE v.vigencia_fim >  ref.hoje
  AND v.vigencia_fim <= ref.hoje + INTERVAL 30 DAY
ORDER BY v.vigencia_fim;
