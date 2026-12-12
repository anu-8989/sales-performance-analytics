-- =============================================================================
-- Sales Performance Analytics Queries (SQLite)
-- Demonstrates multi-table JOINs, CTEs (WITH), and Window Functions
-- =============================================================================

-- @name: revenue_by_region
-- 1. Revenue & Deal Performance by Region (Multi-table JOIN + CTE + Window Functions)
WITH regional_metrics AS (
    SELECT
        c.region                                                      AS region,
        COUNT(DISTINCT c.customer_id)                                 AS total_customers,
        COUNT(DISTINCT o.order_id)                                    AS total_deals,
        SUM(CASE WHEN o.stage = 'Closed Won' THEN 1 ELSE 0 END)       AS won_deals,
        ROUND(
            SUM(CASE WHEN o.stage = 'Closed Won' THEN o.total_amount ELSE 0 END),
            2
        )                                                             AS total_revenue,
        ROUND(
            AVG(CASE WHEN o.stage = 'Closed Won' THEN o.total_amount END),
            2
        )                                                             AS avg_won_deal_size,
        ROUND(
            SUM(CASE WHEN o.stage = 'Closed Won' THEN 1.0 ELSE 0.0 END)
            * 100.0 / COUNT(*),
            2
        )                                                             AS win_rate_pct,
        COUNT(DISTINCT sr.rep_id)                                     AS active_reps
    FROM orders o
    INNER JOIN customers c   ON o.customer_id = c.customer_id
    INNER JOIN sales_reps sr ON o.rep_id      = sr.rep_id
    INNER JOIN products p    ON o.product_id  = p.product_id
    GROUP BY c.region
)
SELECT
    RANK() OVER (ORDER BY total_revenue DESC)                         AS revenue_rank,
    region,
    total_customers,
    active_reps,
    total_deals,
    won_deals,
    win_rate_pct,
    total_revenue,
    avg_won_deal_size,
    ROUND(total_revenue * 100.0 / SUM(total_revenue) OVER (), 2)      AS revenue_share_pct
FROM regional_metrics
ORDER BY total_revenue DESC;


-- @name: mom_revenue_growth
-- 2. Month-over-Month (MoM) Revenue Growth & Rolling 3-Month Average (CTE + LAG + Rolling Window)
WITH monthly_revenue AS (
    SELECT
        strftime('%Y-%m', o.close_date)                               AS sales_month,
        substr(o.close_date, 1, 4)                                    AS sales_year,
        COUNT(o.order_id)                                             AS won_orders,
        COUNT(DISTINCT o.customer_id)                                 AS active_customers,
        ROUND(SUM(o.total_amount), 2)                                 AS monthly_revenue,
        ROUND(AVG(o.total_amount), 2)                                 AS avg_deal_value
    FROM orders o
    INNER JOIN customers c ON o.customer_id = c.customer_id
    WHERE o.stage = 'Closed Won'
    GROUP BY strftime('%Y-%m', o.close_date), substr(o.close_date, 1, 4)
),
revenue_with_lag AS (
    SELECT
        sales_month,
        sales_year,
        won_orders,
        active_customers,
        monthly_revenue,
        avg_deal_value,
        LAG(monthly_revenue) OVER (ORDER BY sales_month)              AS prev_month_revenue,
        ROUND(
            AVG(monthly_revenue) OVER (
                ORDER BY sales_month
                ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
            ),
            2
        )                                                             AS rolling_3m_avg_revenue,
        ROUND(
            SUM(monthly_revenue) OVER (
                PARTITION BY sales_year
                ORDER BY sales_month
            ),
            2
        )                                                             AS ytd_cumulative_revenue
    FROM monthly_revenue
)
SELECT
    sales_month,
    won_orders,
    active_customers,
    monthly_revenue,
    prev_month_revenue,
    ROUND(monthly_revenue - prev_month_revenue, 2)                    AS mom_revenue_delta,
    ROUND(
        (monthly_revenue - prev_month_revenue) * 100.0 / NULLIF(prev_month_revenue, 0),
        2
    )                                                                 AS mom_growth_pct,
    rolling_3m_avg_revenue,
    ytd_cumulative_revenue,
    avg_deal_value
FROM revenue_with_lag
ORDER BY sales_month;


-- @name: win_rate_segment_discount
-- 3. Win Rate by Customer Segment and Discount Level (Multi-table JOIN + CTEs + Partitioned Window Rank)
WITH classified_deals AS (
    SELECT
        c.segment,
        CASE
            WHEN o.discount_pct = 0    THEN 'No Discount (0%)'
            WHEN o.discount_pct <= 10  THEN 'Low (1-10%)'
            WHEN o.discount_pct <= 20  THEN 'Medium (11-20%)'
            ELSE 'High (21%+)'
        END                                                           AS discount_level,
        CASE
            WHEN o.discount_pct = 0    THEN 1
            WHEN o.discount_pct <= 10  THEN 2
            WHEN o.discount_pct <= 20  THEN 3
            ELSE 4
        END                                                           AS discount_sort_order,
        o.stage,
        o.total_amount,
        p.category                                                    AS product_category
    FROM orders o
    INNER JOIN customers c ON o.customer_id = c.customer_id
    INNER JOIN products p  ON o.product_id  = p.product_id
),
segment_discount_agg AS (
    SELECT
        segment,
        discount_level,
        discount_sort_order,
        COUNT(*)                                                      AS total_deals,
        SUM(CASE WHEN stage = 'Closed Won' THEN 1 ELSE 0 END)         AS won_deals,
        ROUND(
            SUM(CASE WHEN stage = 'Closed Won' THEN 1.0 ELSE 0.0 END)
            * 100.0 / COUNT(*),
            2
        )                                                             AS win_rate_pct,
        ROUND(
            SUM(CASE WHEN stage = 'Closed Won' THEN total_amount ELSE 0 END),
            2
        )                                                             AS won_revenue,
        ROUND(
            AVG(CASE WHEN stage = 'Closed Won' THEN total_amount END),
            2
        )                                                             AS avg_won_deal_value
    FROM classified_deals
    GROUP BY segment, discount_level, discount_sort_order
)
SELECT
    segment,
    discount_level,
    discount_sort_order,
    total_deals,
    won_deals,
    win_rate_pct,
    ROUND(
        win_rate_pct - AVG(win_rate_pct) OVER (PARTITION BY segment),
        2
    )                                                                 AS win_rate_vs_segment_avg_pp,
    RANK() OVER (
        PARTITION BY segment
        ORDER BY win_rate_pct DESC
    )                                                                 AS win_rate_rank_in_segment,
    won_revenue,
    avg_won_deal_value
FROM segment_discount_agg
ORDER BY segment, discount_sort_order;


-- @name: top_customers
-- 4. Top Customers by Lifetime Won Revenue (Multi-table JOIN + CTE + DENSE_RANK + Cumulative Pareto Share)
WITH customer_orders AS (
    SELECT
        c.customer_id,
        c.company_name,
        c.region,
        c.segment,
        c.industry,
        COUNT(o.order_id)                                             AS total_deals,
        SUM(CASE WHEN o.stage = 'Closed Won' THEN 1 ELSE 0 END)       AS won_orders,
        ROUND(
            SUM(CASE WHEN o.stage = 'Closed Won' THEN 1.0 ELSE 0.0 END)
            * 100.0 / COUNT(*),
            2
        )                                                             AS win_rate_pct,
        ROUND(
            SUM(CASE WHEN o.stage = 'Closed Won' THEN o.total_amount ELSE 0 END),
            2
        )                                                             AS total_won_revenue,
        ROUND(
            AVG(CASE WHEN o.stage = 'Closed Won' THEN o.discount_pct END),
            2
        )                                                             AS avg_won_discount_pct,
        COUNT(DISTINCT CASE WHEN o.stage = 'Closed Won' THEN p.category END) AS categories_adopted,
        MAX(CASE WHEN o.stage = 'Closed Won' THEN o.close_date END)   AS last_won_date
    FROM customers c
    INNER JOIN orders o   ON c.customer_id = o.customer_id
    INNER JOIN products p ON o.product_id  = p.product_id
    GROUP BY c.customer_id, c.company_name, c.region, c.segment, c.industry
    HAVING won_orders > 0
)
SELECT
    DENSE_RANK() OVER (ORDER BY total_won_revenue DESC)               AS overall_rank,
    RANK() OVER (
        PARTITION BY region
        ORDER BY total_won_revenue DESC
    )                                                                 AS regional_rank,
    customer_id,
    company_name,
    region,
    segment,
    industry,
    total_deals,
    won_orders,
    win_rate_pct,
    total_won_revenue,
    avg_won_discount_pct,
    categories_adopted,
    last_won_date,
    ROUND(
        SUM(total_won_revenue) OVER (
            ORDER BY total_won_revenue DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) * 100.0 / SUM(total_won_revenue) OVER (),
        2
    )                                                                 AS cumulative_revenue_pct
FROM customer_orders
ORDER BY total_won_revenue DESC
LIMIT 25;


-- @name: category_performance
-- 5. Product Category Performance Summary (Multi-table JOIN + Window Share)
WITH category_agg AS (
    SELECT
        p.category,
        COUNT(o.order_id)                                             AS total_deals,
        SUM(CASE WHEN o.stage = 'Closed Won' THEN 1 ELSE 0 END)       AS won_orders,
        ROUND(
            SUM(CASE WHEN o.stage = 'Closed Won' THEN o.total_amount ELSE 0 END),
            2
        )                                                             AS total_revenue,
        ROUND(
            AVG(CASE WHEN o.stage = 'Closed Won' THEN o.discount_pct END),
            2
        )                                                             AS avg_discount_pct
    FROM orders o
    INNER JOIN products p  ON o.product_id  = p.product_id
    INNER JOIN customers c ON o.customer_id = c.customer_id
    GROUP BY p.category
)
SELECT
    RANK() OVER (ORDER BY total_revenue DESC)                         AS category_rank,
    category,
    total_deals,
    won_orders,
    ROUND(won_orders * 100.0 / total_deals, 2)                        AS win_rate_pct,
    total_revenue,
    ROUND(total_revenue * 100.0 / SUM(total_revenue) OVER (), 2)      AS revenue_share_pct,
    avg_discount_pct
FROM category_agg
ORDER BY total_revenue DESC;
