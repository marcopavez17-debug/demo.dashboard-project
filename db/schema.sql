-- Esquema de ventas para el dashboard de PYMEs (PostgreSQL)
-- Ejecutar con: python db/init_db.py (idempotente, no borra datos existentes)

CREATE TABLE IF NOT EXISTS regiones (
    id      SERIAL PRIMARY KEY,
    nombre  VARCHAR(80) NOT NULL UNIQUE,
    pais    VARCHAR(60) NOT NULL DEFAULT 'Chile'
);

CREATE TABLE IF NOT EXISTS categorias (
    id      SERIAL PRIMARY KEY,
    nombre  VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS productos (
    id            SERIAL PRIMARY KEY,
    sku           VARCHAR(20) NOT NULL UNIQUE,
    nombre        VARCHAR(120) NOT NULL,
    categoria_id  INT NOT NULL REFERENCES categorias(id),
    precio_lista  NUMERIC(12,2) NOT NULL CHECK (precio_lista >= 0),
    costo         NUMERIC(12,2) NOT NULL CHECK (costo >= 0),
    activo        BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS clientes (
    id         SERIAL PRIMARY KEY,
    nombre     VARCHAR(120) NOT NULL,
    email      VARCHAR(120) UNIQUE,
    region_id  INT NOT NULL REFERENCES regiones(id),
    creado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS vendedores (
    id         SERIAL PRIMARY KEY,
    nombre     VARCHAR(120) NOT NULL,
    region_id  INT NOT NULL REFERENCES regiones(id)
);

CREATE TABLE IF NOT EXISTS ventas (
    id           BIGSERIAL PRIMARY KEY,
    fecha_hora   TIMESTAMPTZ NOT NULL DEFAULT now(),
    cliente_id   INT NOT NULL REFERENCES clientes(id),
    vendedor_id  INT REFERENCES vendedores(id),
    region_id    INT NOT NULL REFERENCES regiones(id),
    canal        VARCHAR(20) NOT NULL CHECK (canal IN ('Online','Tienda','Telefono','Distribuidor')),
    estado       VARCHAR(20) NOT NULL DEFAULT 'completada' CHECK (estado IN ('completada','pendiente','cancelada')),
    medio_pago   VARCHAR(20) NOT NULL CHECK (medio_pago IN ('Tarjeta','Transferencia','Efectivo','Webpay')),
    total        NUMERIC(14,2) NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS venta_items (
    id               BIGSERIAL PRIMARY KEY,
    venta_id         BIGINT NOT NULL REFERENCES ventas(id) ON DELETE CASCADE,
    producto_id      INT NOT NULL REFERENCES productos(id),
    cantidad         INT NOT NULL CHECK (cantidad > 0),
    precio_unitario  NUMERIC(12,2) NOT NULL,
    descuento        NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (descuento BETWEEN 0 AND 100)
);

CREATE INDEX IF NOT EXISTS idx_ventas_fecha     ON ventas (fecha_hora);
CREATE INDEX IF NOT EXISTS idx_ventas_region    ON ventas (region_id);
CREATE INDEX IF NOT EXISTS idx_ventas_cliente   ON ventas (cliente_id);
CREATE INDEX IF NOT EXISTS idx_items_venta      ON venta_items (venta_id);
CREATE INDEX IF NOT EXISTS idx_items_producto   ON venta_items (producto_id);

-- Vista contrato: es lo ÚNICO que lee el dashboard.
-- Para un cliente nuevo basta crear una vista con estas mismas columnas.
CREATE OR REPLACE VIEW v_ventas_detalle AS
SELECT
    v.id                                                        AS venta_id,
    v.fecha_hora                                                AS fecha,
    r.nombre                                                    AS region,
    p.nombre                                                    AS producto,
    c.nombre                                                    AS categoria,
    i.cantidad                                                  AS cantidad,
    ROUND(i.cantidad * i.precio_unitario * (1 - i.descuento/100), 2) AS ingreso,
    ROUND(i.cantidad * p.costo, 2)                              AS costo,
    v.canal                                                     AS canal,
    cl.nombre                                                   AS cliente
FROM ventas v
JOIN venta_items i  ON i.venta_id = v.id
JOIN productos p    ON p.id = i.producto_id
JOIN categorias c   ON c.id = p.categoria_id
JOIN regiones r     ON r.id = v.region_id
JOIN clientes cl    ON cl.id = v.cliente_id
WHERE v.estado = 'completada';
