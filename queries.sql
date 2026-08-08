-- Olist E-Commerce Analytics — SQL portfolio queries
-- Revenue KPIs use payment_value. Category revenue uses item price because
-- payment_value cannot be allocated cleanly across individual products.

-- 1) KPI summary: revenue, delivered orders, unique customers and AOV
WITH order_revenue AS (
    SELECT order_id, SUM(payment_value) AS revenue
    FROM order_payments
    GROUP BY order_id
)
SELECT
    ROUND(SUM(orv.revenue), 2) AS total_revenue,
    COUNT(DISTINCT o.order_id) AS delivered_orders,
    COUNT(DISTINCT c.customer_unique_id) AS unique_customers,
    ROUND(SUM(orv.revenue) / COUNT(DISTINCT o.order_id), 2) AS average_order_value
FROM orders o
JOIN order_revenue orv ON o.order_id = orv.order_id
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered';

-- 2) Monthly revenue and order trend
WITH order_revenue AS (
    SELECT order_id, SUM(payment_value) AS revenue
    FROM order_payments
    GROUP BY order_id
)
SELECT
    strftime('%Y-%m', o.order_purchase_timestamp) AS order_month,
    ROUND(SUM(orv.revenue), 2) AS revenue,
    COUNT(DISTINCT o.order_id) AS orders
FROM orders o
JOIN order_revenue orv ON o.order_id = orv.order_id
WHERE o.order_status = 'delivered'
GROUP BY order_month
ORDER BY order_month;

-- 3) Top product categories by item revenue
SELECT
    COALESCE(
        NULLIF(t.product_category_name_english, ''),
        REPLACE(p.product_category_name, '_', ' ')
    ) AS category,
    ROUND(SUM(oi.price), 2) AS item_revenue,
    COUNT(DISTINCT oi.order_id) AS orders
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN products p ON oi.product_id = p.product_id
LEFT JOIN product_category_name_translation t
    ON p.product_category_name = t.product_category_name
WHERE o.order_status = 'delivered'
GROUP BY category
ORDER BY item_revenue DESC
LIMIT 10;

-- 4) State revenue with revenue share using a window function
WITH state_revenue AS (
    SELECT
        c.customer_state AS state,
        SUM(p.payment_value) AS revenue
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_state
)
SELECT
    state,
    ROUND(revenue, 2) AS revenue,
    ROUND(100.0 * revenue / SUM(revenue) OVER (), 2) AS revenue_share_pct,
    RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
FROM state_revenue
ORDER BY revenue DESC;

-- 5) Payment-method mix
SELECT
    payment_type,
    COUNT(*) AS transactions,
    ROUND(SUM(payment_value), 2) AS payment_value,
    ROUND(
        100.0 * SUM(payment_value) /
        SUM(SUM(payment_value)) OVER (),
        2
    ) AS value_share_pct
FROM order_payments p
JOIN orders o ON p.order_id = o.order_id
WHERE o.order_status = 'delivered'
GROUP BY payment_type
ORDER BY payment_value DESC;

-- 6) Top categories ranked by item revenue (CTE + window function)
WITH category_revenue AS (
    SELECT
        COALESCE(
            NULLIF(t.product_category_name_english, ''),
            REPLACE(pr.product_category_name, '_', ' ')
        ) AS category,
        SUM(oi.price) AS revenue
    FROM order_items oi
    JOIN orders o ON oi.order_id = o.order_id
    JOIN products pr ON oi.product_id = pr.product_id
    LEFT JOIN product_category_name_translation t
        ON pr.product_category_name = t.product_category_name
    WHERE o.order_status = 'delivered'
    GROUP BY category
)
SELECT
    category,
    ROUND(revenue, 2) AS revenue,
    DENSE_RANK() OVER (ORDER BY revenue DESC) AS category_rank
FROM category_revenue
ORDER BY revenue DESC
LIMIT 10;

-- 7) Monthly revenue ranking to identify the strongest months
WITH monthly AS (
    SELECT
        strftime('%Y-%m', o.order_purchase_timestamp) AS order_month,
        SUM(p.payment_value) AS revenue
    FROM orders o
    JOIN order_payments p ON o.order_id = p.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY order_month
)
SELECT
    order_month,
    ROUND(revenue, 2) AS revenue,
    RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
FROM monthly
ORDER BY revenue DESC;
