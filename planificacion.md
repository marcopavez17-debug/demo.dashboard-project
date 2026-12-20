# Planificación: Dashboard de Ventas en Tiempo Real para PYMEs

Stack: **Python + Streamlit + ECharts + PostgreSQL (Neon)**. Hosting gratuito: **Streamlit Community Cloud** (app) + **Neon** (Postgres).

## 1. Objetivos
- Ventas casi en tiempo real de una empresa, accesible desde PC y celular en cualquier lugar.
- Filtros por **región**, **producto** y **rango de fechas**.
- KPIs comparados contra el periodo anterior y gráficos interactivos.
- BD Postgres realista en la nube, fácil de conectar a las BD de futuros clientes mediante una vista contrato.
- Demo pública y gratuita.

## 2. Arquitectura
```
Navegador / Celular ──HTTPS──▶ Streamlit (app.py) ──SQLAlchemy + pg8000 (SSL)──▶ Neon Postgres
       ▲ @st.fragment(run_every="10s")                                                ▲
                                                                   simulador.py / GitHub Actions
```
Estructura: `app.py`, `requirements.txt`, `src/` (`db.py`, `urlpg.py`, `queries.py`, `charts.py`), `db/` (`schema.sql`, `init_db.py`, `seed.py`, `simulador.py`, `common.py`, `onboarding_cliente.sql`), `.streamlit/`, `.github/workflows/simulador.yml`.

## 3. Base de datos PostgreSQL en Neon (HECHO)
- Proyecto Neon vinculado: `mute-feather-14003734` (`production`).
- Tablas: `regiones`, `categorias`, `productos`, `clientes`, `vendedores`, `ventas`, `venta_items`.
- Índices por fecha, región, cliente y producto.
- **Vista contrato `v_ventas_detalle`**: `venta_id, fecha, region, producto, categoria, cantidad, ingreso, costo, canal, cliente`. El dashboard solo lee esta vista.
- `seed.py`: carga por lotes de ~12 meses de historial realista (`es_CL`).
- `simulador.py`: ventas en vivo cada 2–5 s (`--lote N` para GitHub Actions).
- Driver: **pg8000** con contexto TLS verificado automático (`src/urlpg.py`).

## 4. Integración de clientes futuros (HECHO)
1. **Contrato de datos**: la vista `v_ventas_detalle`.
2. **Script plantilla** (`db/onboarding_cliente.sql`): mapea las tablas reales del cliente a `v_ventas_detalle` sin modificar el código Python.
3. **Seguridad**: rol de solo lectura (`GRANT SELECT ON v_ventas_detalle`), conexión cifrada SSL (`sslmode=require`) y credenciales en `st.secrets`.
4. **Otros orígenes**: otros motores SQL vía SQLAlchemy o archivos Excel/CSV cargados a Postgres.

## 5. Dashboard Streamlit (HECHO)
- **Sidebar**: región y producto (`st.multiselect`) + rango de fechas (`st.date_input`).
- **KPIs** (`st.metric` con delta): ventas totales, pedidos, ticket promedio, unidades y margen %.
- **Gráficos interactivos** (`st.echarts_chart`): serie temporal con zoom, barras por región, top 10 productos, donas por categoría y canal, y distribución día × hora.
- **Tabla** de últimas ventas + botón `Descargar CSV`.
- **Tiempo real**: `@st.fragment(run_every="10s")`, `@st.cache_data(ttl=10)` y agregaciones `GROUP BY` en SQL.

## 6. Despliegue gratuito en internet
- **Base de datos Neon**: lista en la nube.
- **GitHub + Streamlit Community Cloud**: publicar repositorio y configurar `[db].url` en Secrets (pasos detallados en `DESPLIEGUE.md`).
- **GitHub Actions**: `.github/workflows/simulador.yml` mantiene ventas frescas cada ~10 min.

## 7. Estado de las fases
| Fase | Estado |
|---|---|
| 1. Preparación (venv, estructura, git) | Hecho |
| 2. Base de datos (schema, índices, vista contrato) | Hecho |
| 3. Datos (seed en lotes + simulador en vivo) | Hecho |
| 4. Dashboard v1 (conexión SSL, filtros, KPIs) | Hecho |
| 5. Gráficos ECharts, CSV y tiempo real | Hecho |
| 6. Plantilla de onboarding para clientes (`onboarding_cliente.sql`) | Hecho |
| 7. Base en la nube (Neon vinculada y poblada) | Hecho |
| 8. Publicación final (push a GitHub + Streamlit Cloud) | Listo para subir (`DESPLIEGUE.md`) |
