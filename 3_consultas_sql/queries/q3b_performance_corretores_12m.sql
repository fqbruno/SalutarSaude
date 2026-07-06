-- ============================================================================
-- Q3b — Performance dos corretores nos ultimos 12 meses (COMPLEMENTO de Q3)
-- ----------------------------------------------------------------------------
-- Recorte de 12 meses para dar robustez estatistica ao ranking de corretores,
-- ja que o trimestre isolado tem amostra minima. Normaliza por mes de casa ativo
-- na janela de 12m (ou desde a admissao, se mais recente).
-- ============================================================================
WITH ref AS (SELECT DATE '2025-06-30' AS hoje),
janela AS (
    SELECT
        v.corretor_id,
        SUM(v.valor_mensal) AS valor_vendido,
        COUNT(*)            AS n_contratos,
        SUM(v.num_vidas)    AS vidas
    FROM fato_vendas v CROSS JOIN ref
    WHERE v.data_venda >  ref.hoje - INTERVAL 12 MONTH
      AND v.data_venda <= ref.hoje
    GROUP BY v.corretor_id
)
SELECT
    c.corretor_nome,
    c.senioridade,
    c.regiao,
    ROUND(j.valor_vendido, 2) AS valor_vendido,
    j.n_contratos,
    j.vidas,
    LEAST(12, GREATEST(1, date_diff('month',
        GREATEST(c.data_admissao, ref.hoje - INTERVAL 12 MONTH), ref.hoje))) AS meses_ativos_12m,
    ROUND(j.valor_vendido / LEAST(12, GREATEST(1, date_diff('month',
        GREATEST(c.data_admissao, ref.hoje - INTERVAL 12 MONTH), ref.hoje))), 2) AS valor_por_mes_ativo
FROM janela j
JOIN dim_corretor c USING (corretor_id)
CROSS JOIN ref
ORDER BY valor_por_mes_ativo DESC;
