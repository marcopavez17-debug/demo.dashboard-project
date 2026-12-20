-- Plantilla para integrar la base de datos real de un cliente al dashboard.
-- El código Python NO se modifica: basta adaptar este SELECT a las tablas del cliente
-- manteniendo exactamente estos nombres y tipos de columna en la vista v_ventas_detalle.

CREATE OR REPLACE VIEW v_ventas_detalle AS
SELECT
    o.id::bigint                          AS venta_id,
    o.created_at::timestamptz             AS fecha,
    COALESCE(s.region_name, 'Sin región') AS region,
    p.product_name::varchar               AS producto,
    COALESCE(p.category_name, 'General')  AS categoria,
    oi.qty::int                           AS cantidad,
    ROUND(oi.line_total, 2)::numeric      AS ingreso,
    ROUND(oi.qty * p.unit_cost, 2)::numeric AS costo,
    COALESCE(o.channel, 'Tienda')::varchar AS canal,
    COALESCE(cu.full_name, 'Cliente')::varchar AS cliente
FROM orders_cliente o                     -- <-- reemplazar por tabla cabecera del cliente
JOIN order_items_cliente oi ON oi.order_id = o.id
JOIN products_cliente p     ON p.id = oi.product_id
LEFT JOIN stores_cliente s  ON s.id = o.store_id
LEFT JOIN customers_cliente cu ON cu.id = o.customer_id
WHERE o.status = 'paid';

-- Usuario de solo lectura exclusivo para el dashboard:
-- CREATE ROLE dashboard_ro WITH LOGIN PASSWORD 'CAMBIAR_CLAVE_SEGURA';
-- GRANT USAGE ON SCHEMA public TO dashboard_ro;
-- GRANT SELECT ON v_ventas_detalle TO dashboard_ro;
