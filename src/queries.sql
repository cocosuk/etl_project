-- dim_customers, dim_products (dimensions)
-- fact_orders, fact_payments, fact_events (facts)

-- 1. Топ-10 клиентов по сумме покупок
SELECT 
    c.customer_id,
    c.full_name_clean AS customer_name,
    COUNT(o.order_id) AS total_orders,
    ROUND(SUM(o.quantity * o.unit_price), 2) AS total_revenue,
    ROUND(AVG(o.quantity * o.unit_price), 2) AS avg_order_value
FROM dim_customers c
JOIN fact_orders o ON c.customer_id = o.customer_id
WHERE o.status != 'cancelled'
  AND o.customer_id IS NOT NULL
GROUP BY c.customer_id, c.full_name_clean
ORDER BY total_revenue DESC
LIMIT 10;


-- 2. Выручка по месяцам
SELECT 
    DATE_TRUNC('month', o.order_timestamp) AS month,
    COUNT(DISTINCT o.order_id) AS orders_count,
    SUM(o.quantity * o.unit_price) AS monthly_revenue,
    ROUND(SUM(o.quantity * o.unit_price) / COUNT(DISTINCT o.order_id), 2) AS avg_order_value
FROM fact_orders o
WHERE o.order_timestamp IS NOT NULL 
  AND o.status != 'cancelled'
GROUP BY DATE_TRUNC('month', o.order_timestamp)
ORDER BY month;


-- 3. Самые популярные товары
SELECT 
    p.product_id,
    p.product_name,
    p.category,
    SUM(o.quantity) AS total_sold,
    COUNT(DISTINCT o.order_id) AS orders_count,
    ROUND(SUM(o.quantity * o.unit_price), 2) AS total_revenue
FROM dim_products p
JOIN fact_orders o ON p.product_id = o.product_id
WHERE o.status != 'cancelled'
GROUP BY p.product_id, p.product_name, p.category
ORDER BY total_sold DESC
LIMIT 15;


-- 4. Последняя активность топ-5 самых активных покупателей
WITH top_buyers AS (
    SELECT 
        customer_id,
        COUNT(order_id) AS total_orders,
        SUM(quantity * unit_price) AS total_spent,
        MAX(order_timestamp) AS last_order_date
    FROM fact_orders
    WHERE status != 'cancelled'
      AND customer_id IS NOT NULL
    GROUP BY customer_id
    ORDER BY total_spent DESC
    LIMIT 5
)
SELECT 
    tb.customer_id,
    c.full_name_clean AS customer_name,
    tb.total_orders,
    ROUND(tb.total_spent, 2) AS total_spent,
    tb.last_order_date,
    ROUND(EXTRACT(DAY FROM CURRENT_DATE - tb.last_order_date), 0) AS days_since_last_order
FROM top_buyers tb
JOIN dim_customers c ON tb.customer_id = c.customer_id
ORDER BY tb.total_spent DESC;


-- 5. Пользователи без заказов
SELECT 
    c.customer_id,
    c.full_name_clean,
    c.email,
    c.created_at,
    COUNT(o.order_id) AS orders_count
FROM dim_customers c
LEFT JOIN fact_orders o ON c.customer_id = o.customer_id
WHERE o.order_id IS NULL
GROUP BY c.customer_id, c.full_name_clean, c.email, c.created_at
ORDER BY c.customer_id;