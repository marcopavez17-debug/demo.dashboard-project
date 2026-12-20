# Planificación: Dashboard de Ventas en Tiempo Real para PYMEs

Stack: **Python + Streamlit + PostgreSQL**. Hosting gratuito: **Streamlit Community Cloud** (app) + **Neon** o **Supabase** (Postgres).

## 1. Objetivos
- Ventas casi en tiempo real de una empresa.
- Filtros por **región**, **producto** y **fecha**.
- KPIs y gráficos interactivos.
- BD Postgres realista, fácil de reemplazar por la BD de futuros clientes.
- Demo pública y gratuita.

## 2. Arquitectura
```
Streamlit (app.py) --SQLAlchemy--> PostgreSQL (Docker local / Neon)
        ^ st.fragment(run_every)          ^ simulador de ventas
```
Estructura: `app.py`, `requirements.txt`, `src/` (db, queries, kpis, charts, config_cliente), `db/` (schema.sql, init_db.py, seed.py, simulador.py, common.py), `.streamlit/`.

## 3. Base de datos (HECHO)
- Tablas: `regiones`, `categorias`, `productos`, `clientes`, `vendedores`, `ventas`, `venta_items`.
- Índices por fecha, región, cliente, producto.
- **Vista contrato `v_ventas_detalle`**: `venta_id, fecha, region, producto, categoria, cantidad, ingreso, costo, canal, cliente`. El dashboard solo lee esta vista.
- `seed.py`: ~37.000 líneas de venta en 12 meses (Faker). `simulador.py`: ventas en vivo (`--lote N` para GitHub Actions).
- Driver: **pg8000** (Python puro; psycopg 3 bloqueado por política de Windows).

## 4. Integración de clientes futuros
1. Contrato de datos: la vista `v_ventas_detalle`.
2. Script SQL de mapeo por cliente que crea esa vista en su BD.
3. Configuración por cliente (URL, nombre de vista, logo/colores) en secrets.
4. Usuario de BD solo lectura + SSL.
5. Otros motores vía SQLAlchemy; Excel/CSV vía carga a Postgres.

## 5. Dashboard
- Sidebar: región, producto (multiselect), rango de fechas.
- KPIs: ventas totales, pedidos, ticket promedio, unidades, margen %, ventas de hoy (con delta).
- Gráficos Plotly: línea temporal, barras por región, top 10 productos, dona por categoría/canal, heatmap día×hora.
- Tabla de últimas ventas + descarga CSV.
- Tiempo real: `@st.fragment(run_every="10s")`, `@st.cache_data(ttl=10)`, agregación en SQL.

## 6. Despliegue gratuito
Streamlit Community Cloud (app) + Neon/Supabase (Postgres) + GitHub Actions cron (simulador). Secrets en el panel de Streamlit; `.env` y `secrets.toml` fuera de git.

## 7. Fases
| Fase | Estado |
|---|---|
| 1. Preparación (venv, estructura) | Hecho |
| 2. Base de datos (schema, vista) | Hecho |
| 3. Datos (seed, simulador) | Hecho |
| 4. Dashboard v1 (conexión, filtros, KPIs) | Pendiente |
| 5. Gráficos y tiempo real | Pendiente |
| 6. Multi-cliente | Pendiente |
| 7. Despliegue (Neon + Streamlit Cloud + Actions) | Pendiente |
| 8. Pulido | Pendiente |

## 8. Riesgos
Free tiers que duermen (despertar antes de la demo); lentitud con muchos datos (SQL agregado, índices, caché); esquemas dispares de clientes (contrato + mapeo); credenciales (secrets, solo lectura); demo pública solo con datos ficticios.
