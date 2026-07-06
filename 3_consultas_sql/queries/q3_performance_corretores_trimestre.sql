-- ============================================================================
-- Q3 — Performance dos corretores no ultimo trimestre
--      valor total vendido, nº de contratos e vidas — normalizado de forma justa
-- ----------------------------------------------------------------------------
-- Janela do trimestre: data_venda em (hoje-3M, hoje] -> Abr/2025..Jun/2025.
-- Normalizacao (D6): valor vendido por MES DE CASA ATIVO no trimestre. A formula
-- e robusta a corretores admitidos no meio do trimestre; neste recorte todos ja
-- estavam ativos, entao o divisor e 3 para todos (a normalizacao so difere quem
-- entra/sai no meio da janela).
--
-- RESSALVA DE RIGOR: o trimestre tem apenas 5 contratos (5 corretores, ~1 cada).
-- Amostra pequena demais para um ranking estavel — ver q3b para um recorte de 12m,
-- estatisticamente mais robusto, usado como complemento na apresentacao.
-- ============================================================================
WITH ref AS (SELECT DATE '2025-06-30' AS hoje),
trimestre AS (
    SELECT
        v.corretor_id,
        SUM(v.valor_mensal) AS valor_vendido,
        COUNT(*)            AS n_contratos,
        SUM(v.num_vidas)    AS vidas
    FROM fato_vendas v CROSS JOIN ref
    WHERE v.data_venda >  ref.hoje - INTERVAL 3 MONTH
      AND v.data_venda <= ref.hoje
    GROUP BY v.corretor_id
)
SELECT
    c.corretor_nome,
    c.senioridade,
    c.regiao,
    ROUND(t.valor_vendido, 2)                          AS valor_vendido,
    t.n_contratos,
    t.vidas,
    LEAST(3, GREATEST(1, date_diff('month',
        GREATEST(c.data_admissao, ref.hoje - INTERVAL 3 MONTH), ref.hoje))) AS meses_ativos_trim,
    ROUND(t.valor_vendido / LEAST(3, GREATEST(1, date_diff('month',
        GREATEST(c.data_admissao, ref.hoje - INTERVAL 3 MONTH), ref.hoje))), 2) AS valor_por_mes_ativo
FROM trimestre t
JOIN dim_corretor c USING (corretor_id)
CROSS JOIN ref
ORDER BY valor_por_mes_ativo DESC;
