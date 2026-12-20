"""Consultas SQL parametrizadas y optimizadas para baja latencia en la nube (Neon).
Todas leen ÚNICAMENTE la vista v_ventas_detalle (el contrato de datos para clientes)."""
from datetime import date, timedelta
import json

import pandas as pd
import streamlit as st
from sqlalchemy import bindparam, text

from src.db import get_engine

VISTA = "v_ventas_detalle"
TZ = "America/Santiago"
FECHA_LOCAL = f"(fecha AT TIME ZONE '{TZ}')"
TTL = 10  # segundos de caché (= intervalo de refresco en vivo)


@st.cache_data(ttl=300, show_spinner=False)
def opciones() -> dict:
    sql = text(f"""
        WITH dims AS (
            SELECT DISTINCT region, producto FROM {VISTA}
        )
        SELECT json_build_object(
            'regiones', COALESCE((SELECT json_agg(DISTINCT region ORDER BY region) FROM dims), '[]'::json),
            'productos', COALESCE((SELECT json_agg(DISTINCT producto ORDER BY producto) FROM dims), '[]'::json)
        )::text
    """)
    with get_engine().connect() as conn:
        raw = conn.execute(sql).scalar()
    return json.loads(raw) if raw else {"regiones": [], "productos": []}


@st.cache_data(ttl=TTL, show_spinner=False)
def cargar_tablero(regiones: tuple, productos: tuple, d0: date, d1: date) -> dict:
    """Ejecuta todas las agregaciones del dashboard en una sola consulta SQL a Neon."""
    dias = (d1 - d0).days + 1
    p0 = d0 - timedelta(days=dias)
    unidad = "hour" if (d1 - d0).days <= 1 else "day"

    filtros_extra = []
    params: dict = {
        "p0": p0.isoformat(),
        "d0": d0.isoformat(),
        "d1_next": (d1 + timedelta(days=1)).isoformat(),
    }
    binds = []
    if regiones:
        filtros_extra.append("region IN :regiones")
        params["regiones"] = list(regiones)
        binds.append(bindparam("regiones", expanding=True))
    if productos:
        filtros_extra.append("producto IN :productos")
        params["productos"] = list(productos)
        binds.append(bindparam("productos", expanding=True))

    extra_sql = (" AND " + " AND ".join(filtros_extra)) if filtros_extra else ""

    sql = f"""
    WITH ventana AS (
        SELECT
            venta_id,
            fecha,
            {FECHA_LOCAL} AS fl,
            region,
            producto,
            categoria,
            cantidad,
            ingreso,
            costo,
            canal,
            cliente,
            (fecha >= (CAST(:d0 AS timestamp) AT TIME ZONE '{TZ}')) AS es_actual
        FROM {VISTA}
        WHERE fecha >= (CAST(:p0 AS timestamp) AT TIME ZONE '{TZ}')
          AND fecha <  (CAST(:d1_next AS timestamp) AT TIME ZONE '{TZ}')
          {extra_sql}
    ),
    actual AS (
        SELECT * FROM ventana WHERE es_actual
    ),
    previo AS (
        SELECT * FROM ventana WHERE NOT es_actual
    )
    SELECT json_build_object(
        'actual', (
            SELECT json_build_object(
                'pedidos', COUNT(DISTINCT venta_id)::int,
                'ingreso', COALESCE(SUM(ingreso), 0)::float,
                'unidades', COALESCE(SUM(cantidad), 0)::int,
                'costo', COALESCE(SUM(costo), 0)::float
            ) FROM actual
        ),
        'previo', (
            SELECT json_build_object(
                'pedidos', COUNT(DISTINCT venta_id)::int,
                'ingreso', COALESCE(SUM(ingreso), 0)::float,
                'unidades', COALESCE(SUM(cantidad), 0)::int,
                'costo', COALESCE(SUM(costo), 0)::float
            ) FROM previo
        ),
        'serie', COALESCE((
            SELECT json_agg(t ORDER BY t.fecha) FROM (
                SELECT to_char(date_trunc('{unidad}', fl), 'YYYY-MM-DD"T"HH24:MI:SS') AS fecha,
                       SUM(ingreso)::float AS ingreso
                FROM actual GROUP BY 1
            ) t
        ), '[]'::json),
        'por_region', COALESCE((
            SELECT json_agg(t ORDER BY t.ingreso DESC) FROM (
                SELECT region, SUM(ingreso)::float AS ingreso
                FROM actual GROUP BY 1
            ) t
        ), '[]'::json),
        'top_productos', COALESCE((
            SELECT json_agg(t ORDER BY t.ingreso DESC) FROM (
                SELECT producto, SUM(ingreso)::float AS ingreso
                FROM actual GROUP BY 1 ORDER BY 2 DESC LIMIT 10
            ) t
        ), '[]'::json),
        'por_categoria', COALESCE((
            SELECT json_agg(t ORDER BY t.ingreso DESC) FROM (
                SELECT categoria, SUM(ingreso)::float AS ingreso
                FROM actual GROUP BY 1
            ) t
        ), '[]'::json),
        'por_canal', COALESCE((
            SELECT json_agg(t ORDER BY t.ingreso DESC) FROM (
                SELECT canal, SUM(ingreso)::float AS ingreso
                FROM actual GROUP BY 1
            ) t
        ), '[]'::json),
        'heatmap', COALESCE((
            SELECT json_agg(t) FROM (
                SELECT EXTRACT(isodow FROM fl)::int AS dia,
                       EXTRACT(hour FROM fl)::int AS hora,
                       SUM(ingreso)::float AS ingreso
                FROM actual GROUP BY 1, 2
            ) t
        ), '[]'::json),
        'recientes', COALESCE((
            SELECT json_agg(t) FROM (
                SELECT to_char(fl, 'YYYY-MM-DD HH24:MI:SS') AS fecha,
                       region, producto, cantidad,
                       ingreso::float AS ingreso, canal, cliente
                FROM actual ORDER BY actual.fecha DESC LIMIT 15
            ) t
        ), '[]'::json)
    )::text
    """
    stmt = text(sql)
    if binds:
        stmt = stmt.bindparams(*binds)

    with get_engine().connect() as conn:
        raw = conn.execute(stmt, params).scalar()

    data = json.loads(raw)
    serie_df = pd.DataFrame(data["serie"], columns=["fecha", "ingreso"])
    if not serie_df.empty:
        serie_df["fecha"] = pd.to_datetime(serie_df["fecha"])

    return {
        "actual": data["actual"],
        "previo": data["previo"],
        "serie": serie_df,
        "por_region": pd.DataFrame(data["por_region"], columns=["region", "ingreso"]),
        "top_productos": pd.DataFrame(data["top_productos"], columns=["producto", "ingreso"]),
        "por_categoria": pd.DataFrame(data["por_categoria"], columns=["categoria", "ingreso"]),
        "por_canal": pd.DataFrame(data["por_canal"], columns=["canal", "ingreso"]),
        "heatmap": pd.DataFrame(data["heatmap"], columns=["dia", "hora", "ingreso"]),
        "recientes": pd.DataFrame(
            data["recientes"],
            columns=["fecha", "region", "producto", "cantidad", "ingreso", "canal", "cliente"],
        ),
    }
