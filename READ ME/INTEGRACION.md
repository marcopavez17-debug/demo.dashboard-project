# Guía de Integración para Futuros Clientes (PYMEs)

Este documento explica cómo conectar el dashboard a los datos reales de un cliente cuando cierres una venta, cubriendo desde el contrato técnico hasta los **escenarios reales más comunes en PYMEs** (bases SQL en la nube, ERPs locales en Windows, sistemas de facturación/e-commerce con API como Bsale o Shopify, y planillas Excel/Google Sheets).

---

## 1. El Principio Clave: No tocar el código del Dashboard

El dashboard está diseñado bajo un **Contrato de Datos**. Todo el código Python (`src/queries.py` y `app.py`) lee **únicamente** una vista llamada `v_ventas_detalle` con estas 10 columnas exactas:

| Columna | Tipo esperado en Postgres | Qué representa | Si el cliente NO tiene este dato (fallback seguro) |
|---|---|---|---|
| `venta_id` | `BIGINT` o `TEXT` | Identificador único del pedido/boleta/factura (se usa con `COUNT(DISTINCT venta_id)` para contar pedidos y calcular el ticket promedio). | Si solo tiene filas sueltas sin número de boleta, usar el `id` de la fila. |
| `fecha` | `TIMESTAMPTZ` | Fecha y hora exacta de la venta. | Si solo guarda fecha sin hora (`DATE`), convertir con `(fecha_venta::timestamp AT TIME ZONE 'America/Santiago')`. |
| `region` | `VARCHAR` | Región, sucursal o zona geográfica. | Si tiene una sola tienda o no registra región: `'Casa Matriz'` o `COALESCE(sucursal, 'General')`. |
| `producto` | `VARCHAR` | Nombre del producto o servicio vendido. | `COALESCE(nombre_item, sku, 'Ítem sin nombre')`. |
| `categoria` | `VARCHAR` | Familia o rubro del producto. | `'General'` si no maneja categorías. |
| `cantidad` | `INT` (o `NUMERIC`) | Unidades vendidas en esa línea. | `1` si vende servicios unitarios. |
| `ingreso` | `NUMERIC(12,2)` | Monto neto (o bruto, según acuerdes) cobrado en esa línea ya con descuento aplicado. | **Obligatorio** (es la base de todos los KPIs). |
| `costo` | `NUMERIC(12,2)` | Costo total de esa línea (`cantidad * costo_unitario`). | Si el cliente no registra costos en su sistema, poner `0` (el KPI Margen mostrará `100%`, o puedes ocultar esa tarjeta en 1 línea). |
| `canal` | `VARCHAR` | Canal de venta (`Online`, `Tienda`, `WhatsApp`, `Distribuidor`, etc.). | `'Tienda'` o `'Directo'` si vende por un solo canal. |
| `cliente` | `VARCHAR` | Nombre o razón social del comprador. | `' Consumidor Final'` (muy común en boletas electrónicas anónimas). |

> **Regla de oro para integrar a cualquier cliente:** el objetivo siempre es lograr que sus datos terminen expuestos con esa forma en PostgreSQL, ya sea directamente en su propio Postgres o sincronizados hacia una base Neon dedicada para ese cliente.

---

## 2. Checklist de Diagnóstico (Primera reunión técnica con el cliente)

Antes de elegir cómo integrarlo, hazle estas **6 preguntas** al cliente o a su encargado informático:

1. **¿Dónde se registran hoy las ventas?** (Software propio, ERP como Bsale/Defontana/Laudus/Softland, Shopify/WooCommerce, POS de caja o Excel).
2. **¿Los montos en el dashboard los quiere ver Netos (sin IVA) o Brutos (con el 19% de IVA incluido)?** *(En Chile, contabilidad mira valores Netos; dueños de retail a veces miran Bruto de caja. Defínelo en la fórmula de `ingreso` de la vista para que cuadre al peso con sus reportes).*
3. **¿Cómo se marcan las ventas anuladas o con Nota de Crédito?** *(Para excluirlas en el `WHERE` de la vista o restar notas de crédito).*
4. **¿Qué tan "tiempo real" necesita realmente?** (Al segundo, cada 5 minutos, cada 1 hora o cierre diario).
5. **¿Cuántas boletas/pedidos emite al mes aproximadamente?**
6. **¿Quiénes van a mirar el dashboard?** (Para configurar sus correos de acceso privado).

---

## 3. Los 5 Escenarios Más Comunes en PYMEs y Cómo Integrarlos

### Escenario A: El cliente ya usa PostgreSQL (en AWS RDS, Supabase, Neon, DigitalOcean o VPS)
**Complejidad:** Muy baja (1–2 horas) · **Tiempo real:** Instantáneo (0 retraso).

No necesitas mover sus datos ni crear procesos intermedios:
1. Pide acceso temporal de administrador (o envíale el script a su TI) usando la plantilla `db/onboarding_cliente.sql`.
2. Adapta el `SELECT` de `v_ventas_detalle` a los nombres reales de sus tablas (`facturas`, `detalle_factura`, `articulos`, etc.).
3. Verifica que la columna de fecha de su tabla de ventas tenga un índice (`CREATE INDEX IF NOT EXISTS ...`).
4. Crea un usuario exclusivo de **solo lectura**:
   ```sql
   CREATE ROLE dashboard_ro WITH LOGIN PASSWORD 'CLAVE_LARGA_Y_ALEATORIA';
   GRANT USAGE ON SCHEMA public TO dashboard_ro;
   GRANT SELECT ON v_ventas_detalle TO dashboard_ro;
   ```
5. Autoriza la IP del servidor donde corre el dashboard (si tiene firewall) y conecta `DATABASE_URL` con el usuario `dashboard_ro` y SSL activo.

---

### Escenario B: ERP o sistema local en SQL Server / MySQL (muy común en PYMEs chilenas)
**Ejemplo típico:** ferretería, distribuidora o comercio con un sistema de facturación/caja en Windows Server (SQL Server) o un sistema web en cPanel (MySQL/MariaDB), muchas veces en un PC dentro de la oficina sin IP pública fija.

**Qué NO hacer:** no abras puertos de la base de datos del local directamente a internet ni ejecutes consultas analíticas pesadas cada 10 segundos sobre el viejo PC de caja (podrías poner lenta la emisión de boletas).

**Arquitectura recomendada (Agente *Push* ligero → Neon del cliente):**
1. Creas un proyecto (o base) en **Neon** dedicado a ese cliente con `db/schema.sql` (o una tabla plana `ventas_sync` + la vista `v_ventas_detalle`).
2. En el PC/servidor local del cliente dejas corriendo una **Tarea Programada de Windows** (un script Python de ~50 líneas con `pyodbc` para SQL Server o `pymysql` para MySQL) cada **1 a 3 minutos**.
3. Ese script lee del ERP local únicamente los movimientos nuevos o modificados:
   ```sql
   SELECT ... FROM VentasLocal WHERE FechaModificacion >= @ultima_sincronizacion
   ```
   y hace un `UPSERT` (`INSERT ... ON CONFLICT DO UPDATE`) hacia Neon por conexión saliente cifrada TLS.
4. **Ventajas:**
   - Funciona aunque el local tenga internet con router cerrado, IP dinámica, 4G o Starlink (la conexión sale desde adentro hacia Neon).
   - Si el dashboard recibe muchas visitas desde celulares de los socios, toda la carga la absorbe Neon y el PC de caja del local ni se entera.

*(Alternativa directa solo si su MySQL/SQL Server ya está en la nube y bien dimensionado: SQLAlchemy soporta `mysql+pymysql://` y `mssql+pyodbc://`, pero tendrías que adaptar las funciones específicas de PostgreSQL en `src/queries.py` como `json_build_object` y `date_trunc`. Por mantenimiento, replicar a Neon te permite usar **exactamente el mismo código** para todos tus clientes).*

---

### Escenario C: Sistemas Cloud con API / Webhooks (Bsale, Shopify, WooCommerce, Jumpseller, Mercado Libre, Laudus, Defontana)
**Complejidad:** Media (medio día a 2 días por conector, luego reutilizable para todos los clientes que usen ese mismo software).

Estos sistemas SaaS no entregan acceso SQL a su base de datos, sino una **API REST** (con un Token de acceso) y/o **Webhooks**. Tienes dos modalidades complementarias:

1. **Modalidad Webhook (Tiempo real al segundo — ideal para Shopify, WooCommerce, Jumpseller, Bsale):**
   - Configuras en el panel de Shopify/WooCommerce/Bsale un webhook para los eventos `order/paid` y `order/cancelled`.
   - Levantas un receptor HTTP pequeño (por ejemplo en **Neon Functions**, Cloudflare Workers o FastAPI) que verifica la firma de seguridad del webhook, extrae los ítems del JSON recibido y los inserta/actualiza en la base Neon del cliente.
   - A los pocos segundos de que alguien compra en la tienda o pasa por caja, el dashboard se actualiza solo.
2. **Modalidad Sincronizador Incremental (cada 5–10 minutos):**
   - Un cron job (en un servidor ligero, Railway, Cloud Run Scheduler o GitHub Actions privado) consulta la API del sistema (`GET /v1/documents.json` en Bsale o `/wp-json/wc/v3/orders` en WooCommerce) pidiendo las ventas de los últimos minutos, y hace `UPSERT` en Neon.
   - Es muy recomendable combinar ambos o usar el sincronizador incremental cada 5 min porque se recupera solo si algún webhook falló.

---

### Escenario D: El cliente trabaja con Excel, Google Sheets o reportes CSV del SII / POS cerrado
**Ejemplo típico:** empresa de servicios, comercio pequeño o negocio que descarga el reporte del POS (Transbank/Getnet/ERP cerrado) o registra ventas en una planilla compartida.

1. **Si usa Google Sheets:**
   - Define con el cliente una hoja con columnas fijas (`Fecha | N° Pedido | Región/Sucursal | Producto | Categoría | Cantidad | Monto | Costo | Canal | Cliente`).
   - Con una *Service Account* gratuita de Google Cloud compartida en modo lector con esa planilla, un script Python lee la hoja cada 5 minutos y sincroniza la base Neon del cliente. El cliente sigue usando su Google Sheets de siempre y ve su dashboard en el celular.
2. **Si descarga archivos Excel (`.xlsx`) o `.csv`:**
   - Creas un pequeño script o una segunda pestaña protegida con clave en el mismo Streamlit con `st.file_uploader("Subir reporte de ventas")` que lee el archivo con `pandas`, valida las columnas y hace `UPSERT` en Neon evitando duplicar folios/boletas ya cargadas.

---

## 4. Cómo Operar Múltiples Clientes (Arquitectura Comercial)

Cuando empieces a sumar clientes reales, **nunca mezcles datos reales en la app pública de demostración**:

| Aspecto | Tu Demo Comercial (actual) | Clientes Reales en Producción |
|---|---|---|
| **Datos** | 100% ficticios (`seed.py` + `simulador.py`). | Reales del cliente (aislados por cliente). |
| **Base de datos** | Proyecto Neon de demo. | **1 proyecto o base Neon independiente por cliente** (aislamiento total de credenciales y backups). |
| **Acceso web** | URL pública abierta para mostrar rápido por WhatsApp/reunión. | **Acceso privado obligatorio con Login** (`st.login` con Google/Microsoft/Auth0 o plataforma con control de acceso). |
| **Hosting de la app** | Streamlit Community Cloud (gratis, puede dormir tras horas sin uso). | Contenedor dedicado (Cloud Run / Railway / Render) para que no duerma y puedas cobrar suscripción mensual con confianza. |
| **Personalización** | Tema base. | Cambiar color corporativo en `.streamlit/config.toml`, zona horaria `TZ` en `src/queries.py` (si está fuera de Chile) y logo del cliente con `st.logo("logo_cliente.png")`. |

---

## 5. Protocolo de Puesta en Marcha (*Go-Live* en 4 pasos)

Antes de entregarle el enlace final a un cliente nuevo, completa siempre esta verificación:

1. **Cuadratura financiera (obligatoria):**
   Elige un mes ya cerrado (ej. el mes pasado) y compara los números del dashboard contra el reporte oficial del ERP o carpeta tributaria del SII del cliente:
   - ¿Coincide exactamente `Ventas totales`? *(Si difiere por ~19%, revisa Neto vs. Bruto con IVA; si difiere por poco, revisa Notas de Crédito, despachos o ventas anuladas).*
   - ¿Coincide la cantidad de `Pedidos` (boletas + facturas)?
2. **Auditoría de seguridad:**
   - Confirma que `DATABASE_URL` del dashboard usa el usuario `dashboard_ro` (prueba ejecutar un `DELETE` o `INSERT` con ese usuario: **debe fallar con permiso denegado**).
   - Confirma que la conexión usa SSL y que ningún archivo `.env` ni `secrets.toml` está en Git.
   - Confirma que nadie sin iniciar sesión puede abrir la URL del cliente.
3. **Prueba en celular real:**
   Abre el dashboard en 4G/5G, filtra por el mes actual, el año completo y una región específica, verificando que responda en menos de 2 segundos.
4. **Alerta de frescura de datos:**
   Si usas un sincronizador (Escenarios B, C o D), verifica el texto `"Actualizado HH:MM:SS"` y la fecha de la primera fila en **Últimas ventas** para confirmar que los datos nuevos están fluyendo según la frecuencia prometida.
