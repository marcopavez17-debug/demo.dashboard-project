"""Consultas SQL parametrizadas. Todas leen SOLO la vista v_ventas_detalle
(el contrato de datos que deben cumplir las BD de cada cliente)."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st
from sqlalchemy import bindparam, text

from src.db import get_engine

VISTA = "v_ventas_detalle"
TZ = "America/Santiago"
FECHA_LOCAL = f"(fecha AT TIME ZONE '{TZ}')"
TTL = 10  # segundos de caché (= refresco en vivo)


def _run(sql: str, regiones, productos, d0: date, d1: date, **extra) -> pd.DataFrame:
    where = [f"{FECHA_LOCAL}::date BETWEEN :d0 AND :d1"]
    params = {"d0": d0, "d1": d1, **extra}
    binds = []
    if regiones:
        where.append("region IN :regiones")
        params["regiones"] = list(regiones)
        binds.append(bindparam("regiones", expanding=True))
    if productos:
        where.append("producto IN :productos")
        params["productos"] = list(productos)
        binds.append(bindparam("productos", expanding=True))
    stmt = text(sql.format(vista=VISTA, where=" AND ".join(where), fl=FECHA_LOCAL))
    if binds:
        stmt = stmt.bindparams(*binds)
    with get_engine().connect() as conn:
        return pd.read_sql(stmt, conn, params=params)


@st.cache_data(ttl=300, show_spinner=False)
def opciones() -> dict:
    with get_engine().connect() as conn:
        regiones = pd.read_sql(text(f"SELECT DISTINCT region FROM {VISTA} ORDER BY 1"), conn)["region"].tolist()
        productos = pd.read_sql(text(f"SELECT DISTINCT producto FROM {VISTA} ORDER BY 1"), conn)["producto"].tolist()
    return {"regiones": regiones, "productos": productos}


@st.cache_data(ttl=TTL, show_spinner=False)
def kpis(regiones, productos, d0, d1) -> dict:
    sql = """SELECT COUNT(DISTINCT venta_id)::int AS pedidos,
                    COALESCE(SUM(ingreso),0)::float AS ingreso,
                    COALESCE(SUM(cantidad),0)::int AS unidades,
                    COALESCE(SUM(costo),0)::float AS costo
             FROM {vista} WHERE {where}"""
    actual = _run(sql, regiones, productos, d0, d1).iloc[0].to_dict()
    dias = (d1 - d0).days + 1
    previo = _run(sql, regiones, productos, d0 - timedelta(days=dias), d0 - timedelta(days=1)).iloc[0].to_dict()
    return {"actual": actual, "previo": previo}


@st.cache_data(ttl=TTL, show_spinner=False)
def serie_tiempo(regiones, productos, d0, d1) -> pd.DataFrame:
    unidad = "hour" if (d1 - d0).days <= 1 else "day"
    sql = """SELECT date_trunc('{u}', {{fl}}) AS fecha, SUM(ingreso)::float AS ingreso
             FROM {{vista}} WHERE {{where}} GROUP BY 1 ORDER BY 1""".format(u=unidad)
    return _run(sql, regiones, productos, d0, d1)


@st.cache_data(ttl=TTL, show_spinner=False)
def por_region(regiones, productos, d0, d1) -> pd.DataFrame:
    return _run("""SELECT region, SUM(ingreso)::float AS ingreso FROM {vista}
                   WHERE {where} GROUP BY 1 ORDER BY 2 DESC""", regiones, productos, d0, d1)


@st.cache_data(ttl=TTL, show_spinner=False)
def top_productos(regiones, productos, d0, d1) -> pd.DataFrame:
    return _run("""SELECT producto, SUM(ingreso)::float AS ingreso FROM {vista}
                   WHERE {where} GROUP BY 1 ORDER BY 2 DESC LIMIT 10""", regiones, productos, d0, d1)


@st.cache_data(ttl=TTL, show_spinner=False)
def por_categoria(regiones, productos, d0, d1) -> pd.DataFrame:
    return _run("""SELECT categoria, SUM(ingreso)::float AS ingreso FROM {vista}
                   WHERE {where} GROUP BY 1 ORDER BY 2 DESC""", regiones, productos, d0, d1)


@st.cache_data(ttl=TTL, show_spinner=False)
def por_canal(regiones, productos, d0, d1) -> pd.DataFrame:
    return _run("""SELECT canal, SUM(ingreso)::float AS ingreso FROM {vista}
                   WHERE {where} GROUP BY 1 ORDER BY 2 DESC""", regiones, productos, d0, d1)


@st.cache_data(ttl=TTL, show_spinner=False)
def heatmap(regiones, productos, d0, d1) -> pd.DataFrame:
    return _run("""SELECT EXTRACT(isodow FROM {fl})::int AS dia,
                          EXTRACT(hour FROM {fl})::int AS hora,
                          SUM(ingreso)::float AS ingreso
                   FROM {vista} WHERE {where} GROUP BY 1, 2""", regiones, productos, d0, d1)


@st.cache_data(ttl=TTL, show_spinner=False)
def recientes(regiones, productos, d0, d1) -> pd.DataFrame:
    return _run("""SELECT to_char({fl}, 'YYYY-MM-DD HH24:MI:SS') AS fecha, region, producto,
                          cantidad, ingreso::float AS ingreso, canal, cliente
                   FROM {vista} WHERE {where} ORDER BY {fl} DESC LIMIT 15""", regiones, productos, d0, d1)
