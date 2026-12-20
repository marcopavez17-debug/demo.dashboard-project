# Funcionamiento Técnico y Guía de Ingeniería (Senior Software Engineer)

Este documento describe de extremo a extremo cómo opera el sistema **Dashboard de Ventas en Tiempo Real para PYMEs**, la responsabilidad exacta de cada archivo del repositorio y las decisiones de arquitectura, rendimiento, seguridad y escalabilidad que debe considerar un ingeniero de software senior al mantenerlo o evolucionarlo.

---

## 1. Arquitectura y Flujo de Extremo a Extremo

```text
┌───────────────────────────┐         ┌─────────────────────────────────────────┐
│ Fuentes de escritura      │         │ PostgreSQL en la Nube (Neon)            │
│ - db/seed.py (histórico)  │ ──TLS─▶ │  Tablas físicas (ventas, venta_items…)  │
│ - db/simulador.py (vivo)  │         │  Índices B-Tree (idx_ventas_fecha, …)   │
│ - GitHub Actions (cron)   │         │  Vista Contrato: v_ventas_detalle       │
└───────────────────────────┘         └────────────────────┬────────────────────┘
                                                           │
                                        1 sola consulta SQL│(CTE + json_build_object)
                                        vía PgBouncer (-pooler) + SSL verificado
                                                           ▼
┌───────────────────────────┐         ┌─────────────────────────────────────────┐
│ Navegador (PC / Celular)  │ ◀─HTTPS─│ Streamlit Runtime (app.py)              │
│ - Filtros (Sidebar)       │         │ - @st.cache_resource (pool SQLAlchemy)  │
│ - KPIs + Deltas           │         │ - @st.cache_data(ttl=10) (datos)        │
│ - Gráficos Apache ECharts │         │ - @st.fragment(run_every="10s")         │
│ - Tabla + Descarga CSV    │         └─────────────────────────────────────────┘
└───────────────────────────┘
```

### Ciclo de vida de una petición
1. **Arranque del proceso:** `src/db.py` lee la cadena de conexión desde `st.secrets["db"]["url"]` (en producción) o `DATABASE_URL` en `.env` (en local), la pasa por `src/urlpg.py` para configurar el driver `pg8000` con verificación TLS y crea **un único pool de conexiones** compartido en memoria mediante `@st.cache_resource`.
2. **Carga de filtros:** `app.py` llama a `queries.opciones()` (cacheada por 300 segundos) para poblar los selectores de **Región** y **Producto** en la barra lateral, junto al selector de **Fechas**.
3. **Renderizado y tiempo real parcial:** `app.py` ejecuta la función `tablero(...)` decorada con `@st.fragment(run_every="10s")`. Cada 10 segundos Streamlit re-ejecuta **únicamente ese fragmento**, sin recargar la página completa ni cerrar los menús abiertos por el usuario en su celular o PC.
4. **Consulta unificada:** `queries.cargar_tablero(...)` (cacheada por 10 segundos) ejecuta **una sola sentencia SQL** contra la vista `v_ventas_detalle`. PostgreSQL filtra por índice temporal, calcula tanto el periodo actual como el periodo inmediatamente anterior (para las variaciones porcentuales de los KPIs) y devuelve todas las series agregadas en un único objeto JSON compacto.
5. **Visualización:** `src/charts.py` construye especificaciones declarativas de **Apache ECharts** pasando `pandas.DataFrame` en `dataset.source` (serializados por Streamlit en formato columnar Apache Arrow hacia el navegador).

---

## 2. Mapa Completo de Archivos del Proyecto

### 2.1 Raíz del proyecto
| Archivo | Responsabilidad |
|---|---|
| `app.py` | Punto de entrada de la aplicación Streamlit. Configura el layout responsivo (`layout="wide"`), dibuja los filtros en el `sidebar`, coordina el fragmento de auto-refresco cada 10 s, calcula KPIs derivados (ticket promedio y margen bruto), renderiza los 5 gráficos interactivos y expone la tabla de últimas ventas con exportación a CSV (`utf-8-sig` compatible con Excel en español). |
| `requirements.txt` | Dependencias de Python para producción y desarrollo. Fija `streamlit>=1.68.0` (requerido por `st.echarts_chart` y mejoras de fragmentos) y `sqlalchemy>=2.0`, además de `pg8000`, `pandas`, `faker` y `python-dotenv`. |
| `planificacion.md` | Documento vivo de diseño funcional, arquitectura, modelo de datos, fases del proyecto y estado de avance. |
| `DESPLIEGUE.md` | Guía operativa paso a paso para publicar el proyecto en GitHub + Streamlit Community Cloud conectado a Neon y abrirlo desde dispositivos móviles. |
| `.env.example` | Plantilla de ejemplo para la variable `DATABASE_URL` en desarrollo local (sin credenciales reales). |
| `.gitignore` | Reglas de exclusión de Git. Bloquea la subida accidental de secretos (`.env`, `.env.local.bak`, `.streamlit/secrets.toml`, `.neon`), entornos virtuales (`.venv/`), dependencias Node (`node_modules/`) y logs temporales. |
| `neon.ts` | Archivo de Infraestructura como Código (IaC) generado por Neon CLI (`@neon/config`). Define servicios asociados al proyecto y una política automática para que las ramas de prueba no predeterminadas expiren a los 7 días (`ttl: "7d"`). |
| `package.json` / `package-lock.json` | Manifiesto Node.js auxiliar creado por `neon init` para tipado y ejecución de `@neon/config` y `@neon/env`. Streamlit Cloud lo ignora y utiliza `requirements.txt`. |

### 2.2 Paquete `src/` (Lógica de aplicación y acceso a datos)
| Archivo | Responsabilidad |
|---|---|
| `src/__init__.py` | Marca `src` como paquete importable de Python. |
| `src/urlpg.py` | Normalizador de URLs PostgreSQL para SQLAlchemy + `pg8000`. Elimina parámetros de query propios de `libpq` que `pg8000` no acepta (`sslmode`, `channel_binding`, `options`), interpreta si la conexión requiere cifrado y adjunta en `connect_args` un contexto `ssl.create_default_context()` real. Permite pegar cualquier `DATABASE_URL` estándar de Neon sin editarla a mano. |
| `src/db.py` | Resuelve la fuente de configuración (`st.secrets` primero, `.env` después) y expone `get_engine()` decorado con `@st.cache_resource` (`pool_size=3`, `max_overflow=2`, `pool_pre_ping=True`). Detiene la UI con un mensaje claro (`st.error` + `st.stop()`) si falta la credencial. |
| `src/queries.py` | Única capa que emite SQL desde el dashboard. Lee **exclusivamente** la vista `v_ventas_detalle`. Contiene `opciones()` (dimensiones únicas de filtro) y `cargar_tablero()` (CTE unificada que retorna KPIs actuales, KPIs del periodo previo, serie temporal horaria o diaria según el rango, ventas por región, top 10 productos, categorías, canales, matriz día × hora y últimas 15 ventas). |
| `src/charts.py` | Funciones puras (`linea_tiempo`, `barras_horizontales`, `dona`, `heatmap`) que reciben DataFrames y devuelven diccionarios JSON compatibles con Apache ECharts 6.1, sin JavaScript embebido y adaptables automáticamente al modo claro/oscuro de Streamlit. |

### 2.3 Carpeta `db/` (Modelo relacional, carga histórica, simulación y onboarding)
| Archivo | Responsabilidad |
|---|---|
| `db/schema.sql` | Esquema DDL PostgreSQL **idempotente** (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, `CREATE OR REPLACE VIEW`). Crea 7 tablas normalizadas (`regiones`, `categorias`, `productos`, `clientes`, `vendedores`, `ventas`, `venta_items`), 5 índices B-tree estratégicos y la vista contrato `v_ventas_detalle` (filtrando `estado = 'completada'`). |
| `db/common.py` | Módulo compartido por los scripts de consola (`init_db.py`, `seed.py`, `simulador.py`). Su `get_engine(direct=True)` prioriza `DATABASE_URL_UNPOOLED` para operaciones administrativas/masivas y `DATABASE_URL` para operaciones transaccionales cortas. Define pesos realistas de canales/medios de pago y la función transaccional `crear_venta()`. |
| `db/init_db.py` | Script CLI que aplica `db/schema.sql` contra la conexión directa (`direct=True`) sin destruir tablas ni registros previos. |
| `db/seed.py` | Poblador inicial de datos ficticios realistas para Chile (`Faker("es_CL")`). Verifica primero si ya existen ventas para no duplicar datos; si está vacía, carga catálogo con precios/costos coherentes, 600 clientes, 18 vendedores y ~12 meses de ventas usando inserciones multi-fila por lotes (`insert(tabla).values(lote)`) y actualiza el contador `BIGSERIAL` con `setval()`. |
| `db/simulador.py` | Simulador de ventas en tiempo real. Sin argumentos inserta 1 venta cada 2–5 segundos indefinidamente (ideal durante reuniones comerciales); con `--lote N` inserta `N` ventas y termina (usado por CI/CD). |
| `db/onboarding_cliente.sql` | Plantilla SQL lista para adaptar al esquema real de un cliente nuevo: mapea sus tablas hacia la vista `v_ventas_detalle` y documenta la creación del rol de solo lectura `dashboard_ro`. |

### 2.4 Configuración de entorno y automatización (`.streamlit/` y `.github/`)
| Archivo | Responsabilidad |
|---|---|
| `.streamlit/config.toml` | Personalización nativa del tema visual del dashboard (color primario corporativo `#4F46E5`), evitando inyección frágil de CSS. |
| `.streamlit/secrets.toml.example` | Ejemplo del bloque `[db]` que se pega en el panel *Secrets* de Streamlit Community Cloud. |
| `.github/workflows/simulador.yml` | Workflow de GitHub Actions que ejecuta `python db/simulador.py --lote 6` cada ~10 minutos (`cron`) o bajo demanda (`workflow_dispatch`) usando el secret `DATABASE_URL`. |

*(Nota sobre archivos locales no rastreados por Git: `.env` contiene las credenciales activas de Neon, `.env.local.bak` conserva el respaldo de la conexión Docker local, `.neon` guarda el vínculo local de proyecto/rama de Neon CLI y `.venv/` aloja el entorno virtual de Python).*

---

## 3. Lo que debe considerar un Software Engineer Senior

### 3.1 Patrón *Data Contract* (Anti-Corruption Layer en SQL)
El dashboard **jamás** hace `JOIN` ni conoce las tablas `ventas` o `venta_items`. Su única dependencia externa es una relación llamada `v_ventas_detalle` con 10 columnas tipadas. Esto separa por completo el ciclo de vida del producto visual respecto de la heterogeneidad de los ERPs de cada cliente.

### 3.2 Latencia de red (RTT) y consulta SQL de viaje único (*Single-Roundtrip CTE*)
Cuando la aplicación y la base de datos están separadas geográficamente (por ejemplo, desarrollo en Chile contra AWS `us-east-1` en Virginia, ~150 ms de RTT), ejecutar 9 consultas SQL secuenciales implica decenas de viajes de ida y vuelta TCP/TLS (especialmente en el protocolo extendido `PARSE`/`DESCRIBE`/`BIND`/`EXECUTE` de PostgreSQL), sumando >25 segundos en frío.
- **Solución aplicada:** `cargar_tablero()` consolida las 8 agregaciones (KPIs actuales, KPIs previos, serie temporal, regiones, top productos, categorías, canales, mapa de calor y últimas ventas) en **una sola sentencia SQL** con CTEs (`WITH ventana AS (...)`) serializada con `json_build_object`.
- **Doble beneficio:** elimina el cuello de botella de latencia de red y hace que PostgreSQL escanee el rango de fechas en disco/memoria **1 vez en lugar de 8**, reduciendo en ~8x el consumo de *CU-hours* en Neon.

### 3.3 *SARGability* (uso efectivo de índices con zonas horarias)
Un error clásico en SQL analítico es filtrar fechas escribiendo:
```sql
-- ANTI-PATRÓN: envuelve la columna indexada en una expresión y fuerza Sequential Scan
WHERE (fecha AT TIME ZONE 'America/Santiago')::date BETWEEN :d0 AND :d1
```
En `src/queries.py` la transformación se aplica sobre **los parámetros escalares**, dejando la columna `fecha` limpia a la izquierda del operador:
```sql
-- PATRÓN CORRECTO (SARGable): aprovecha Index Scan sobre idx_ventas_fecha
WHERE fecha >= (CAST(:p0 AS timestamp) AT TIME ZONE 'America/Santiago')
  AND fecha <  (CAST(:d1_next AS timestamp) AT TIME ZONE 'America/Santiago')
```
Además, todas las marcas temporales se almacenan en `TIMESTAMPTZ` (UTC) y se proyectan a `America/Santiago`, respetando automáticamente los cambios oficiales de horario de verano/invierno en Chile.

### 3.4 Conexiones *Pooled* vs. *Unpooled* y concurrencia en Streamlit
- **Tráfico de la app (`src/db.py`):** debe apuntar siempre al endpoint **`-pooler`** de Neon (PgBouncer en modo transacción). El pool de SQLAlchemy se limita deliberadamente (`pool_size=3, max_overflow=2`) y usa `pool_pre_ping=True` para reciclar conexiones cerradas cuando el cómputo serverless de Neon entra en suspensión (*scale-to-zero* tras 5 min de inactividad).
- **Migraciones y cargas por lotes (`db/init_db.py`, `db/seed.py`):** usan `get_engine(direct=True)`, que toma `DATABASE_URL_UNPOOLED` para evitar limitaciones de estado de sesión en PgBouncer.
- **Protección contra *Thundering Herd*:** `@st.cache_data(ttl=10)` usa bloqueo por clave de argumentos. Si 30 usuarios abren el dashboard con los mismos filtros simultáneamente y el fragmento se refresca cada 10 s, PostgreSQL ejecuta **1 consulta cada 10 s**, sirviendo a los otros 29 desde memoria RAM.

### 3.5 Driver `pg8000` y seguridad TLS explícita
- Se eligió `pg8000` (Python puro) porque no depende de binarios `libpq.dll` compilados en C, evitando bloqueos de políticas corporativas de Control de Aplicaciones en Windows (WDAC / AppLocker) y simplificando el despliegue multiplataforma.
- **Detalle crítico de seguridad en `src/urlpg.py`:** en `pg8000`, pasar `ssl_context=True` cifra el canal pero **desactiva** `check_hostname` y `verify_mode` (`CERT_NONE`). Por eso `crear_engine_pg()` construye explícitamente `ssl.create_default_context()`, garantizando validación completa del certificado TLS del servidor de base de datos contra ataques *Man-in-the-Middle*.
- **Nota sobre `insert` masivo en `pg8000`:** `cursor.executemany()` en `pg8000` itera fila por fila por red; para cargas masivas siempre debe usarse `insert(tabla).values(lista_de_dicts)` (multi-row `VALUES` en un solo paquete SQL), como hace `db/seed.py`.

### 3.6 Precisión monetaria
En PostgreSQL los precios, costos y totales utilizan `NUMERIC(12,2)` / `NUMERIC(14,2)` (aritmética decimal exacta, nunca `REAL` ni `DOUBLE PRECISION`) para evitar errores de redondeo binario IEEE 754 al sumar miles de transacciones. La conversión a `::float` se realiza únicamente sobre el resultado ya sumado al serializar hacia JSON para visualización.

### 3.7 Superficie de seguridad (Checklist obligatorio antes de pasar a clientes reales)
1. **Prevención de Inyección SQL:** todos los filtros de usuario (`d0`, `d1`, `regiones`, `productos`) viajan como parámetros enlazados (`bindparam` con `expanding=True`). Las constantes `VISTA` y `TZ` en `src/queries.py` son internas del servidor; si en una versión multi-cliente futura provienen de configuración dinámica, **deben validarse contra una lista blanca estricta (regex `^[a-zA-Z0-9_]+$`)** antes de interpolarse en el SQL.
2. **Mínimo privilegio en BD:** la demo usa el rol por defecto de Neon porque inserta ventas simuladas, pero en la BD de un cliente real la aplicación **solo debe conectarse con un rol `READ ONLY`** con `GRANT SELECT` exclusivamente sobre `v_ventas_detalle` (sin acceso a tablas de sueldos, contraseñas ni escritura).
3. **Control de acceso a la aplicación:** una app publicada como pública en Streamlit Community Cloud es accesible para cualquiera que conozca la URL. Para la demo comercial con datos ficticios eso es deseable; **para datos reales de un cliente es obligatorio activar autenticación** (`st.login` con OIDC — Google Workspace / Microsoft Entra ID / Auth0 — o desplegar en infraestructura privada).

### 3.8 Escalabilidad y evolución futura (Cuándo cambiar cada pieza)
- **Volumen de datos (> 2–5 millones de ítems de venta):** cuando el `JOIN` en vivo de `v_ventas_detalle` supere ~300–500 ms incluso con índices, convertir `v_ventas_detalle` en una **Vista Materializada** (`CREATE MATERIALIZED VIEW`) con un índice único y refrescarla cada 1–5 minutos con `REFRESH MATERIALIZED VIEW CONCURRENTLY`, o mantener una tabla resumen diaria/horaria para históricos largos y unir solo el día actual en vivo.
- **Hosting sin *cold-starts* (SLA comercial):** en los planes gratuitos, Streamlit Community Cloud duerme tras horas sin tráfico y Neon Free suspende el cómputo tras 5 minutos inactivo (añadiendo ~1–3 s al primer query). Para clientes con contrato mensual, desplegar el contenedor Docker de Streamlit en **Google Cloud Run**, **Railway** o **Render** y usar el plan **Neon Launch/Scale** si requieren baja latencia permanente o mayor cuota de cómputo.
- **Calidad y observabilidad:** a medida que el código crezca, incorporar pruebas automatizadas en CI (`pytest` sobre `src/urlpg.py`, validación de columnas de `v_ventas_detalle` y `streamlit.testing.v1.AppTest`), tipado estático (`mypy` o `ty`) y monitoreo de excepciones (por ejemplo, Sentry).
