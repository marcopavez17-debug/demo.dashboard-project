from datetime import date, datetime, timedelta

import streamlit as st

from src import charts, queries

st.set_page_config(page_title="Ventas en tiempo real", page_icon=":material/monitoring:", layout="wide")


def clp(x: float) -> str:
    return "$" + f"{x:,.0f}".replace(",", ".")


def delta_pct(actual: float, previo: float):
    if not previo:
        return None
    return f"{(actual - previo) / previo * 100:+.1f}%"


# ---------- Filtros (sidebar) ----------
opts = queries.opciones()
hoy = date.today()

with st.sidebar:
    st.header("Filtros")
    regiones = st.multiselect("Región", opts["regiones"], placeholder="Todas")
    productos = st.multiselect("Producto", opts["productos"], placeholder="Todos")
    rango = st.date_input("Fechas", (hoy - timedelta(days=29), hoy), max_value=hoy, format="DD/MM/YYYY")
    st.caption("Dejar región o producto vacío equivale a «todos».")

st.title("Ventas en tiempo real", icon=":material/monitoring:", anchor=False)

if len(rango) != 2:
    st.info("Selecciona una fecha de inicio y una de término.")
    st.stop()

d0, d1 = rango
regiones, productos = tuple(regiones), tuple(productos)


@st.fragment(run_every="10s")
def tablero(regiones, productos, d0, d1):
    datos = queries.cargar_tablero(regiones, productos, d0, d1)
    a, p = datos["actual"], datos["previo"]
    for d in (a, p):
        d["pedidos"], d["unidades"] = int(d["pedidos"]), int(d["unidades"])
    ticket = a["ingreso"] / a["pedidos"] if a["pedidos"] else 0
    ticket_p = p["ingreso"] / p["pedidos"] if p["pedidos"] else 0
    margen = (a["ingreso"] - a["costo"]) / a["ingreso"] * 100 if a["ingreso"] else 0
    margen_p = (p["ingreso"] - p["costo"]) / p["ingreso"] * 100 if p["ingreso"] else 0

    st.caption(
        f"Actualizado {datetime.now().strftime('%H:%M:%S')} · cambios vs. el periodo anterior de igual duración · "
        f"{d0:%d/%m/%Y} – {d1:%d/%m/%Y} · "
        f"Región: {', '.join(regiones) or 'todas'} · Producto: {', '.join(productos) or 'todos'}"
    )

    with st.container(horizontal=True):
        st.metric("Ventas totales", clp(a["ingreso"]), delta_pct(a["ingreso"], p["ingreso"]), border=True)
        st.metric("Pedidos", f"{a['pedidos']:,}".replace(",", "."), delta_pct(a["pedidos"], p["pedidos"]), border=True)
        st.metric("Ticket promedio", clp(ticket), delta_pct(ticket, ticket_p), border=True)
        st.metric("Unidades", f"{a['unidades']:,}".replace(",", "."), delta_pct(a["unidades"], p["unidades"]), border=True)
        st.metric("Margen", f"{margen:.1f}%", f"{margen - margen_p:+.1f} pp", border=True)

    if not a["pedidos"]:
        st.warning("No hay ventas para los filtros seleccionados.")
        return

    with st.container(border=True):
        st.markdown("**Evolución de ventas**")
        st.echarts_chart(charts.linea_tiempo(datos["serie"]), height=320,
                         alt="Ventas en el tiempo para el periodo y filtros seleccionados")

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Ventas por región**")
        df = datos["por_region"]
        st.echarts_chart(charts.barras_horizontales(df, "region"), height=60 + 40 * len(df),
                         alt="Ventas por región, ordenadas de mayor a menor")
    with c2, st.container(border=True):
        st.markdown("**Top 10 productos**")
        df = datos["top_productos"]
        st.echarts_chart(charts.barras_horizontales(df, "producto"), height=60 + 40 * len(df),
                         alt="Los diez productos más vendidos")

    c3, c4 = st.columns(2)
    with c3, st.container(border=True):
        st.markdown("**Ventas por categoría**")
        st.echarts_chart(charts.dona(datos["por_categoria"], "categoria"), height=320,
                         alt="Participación de cada categoría en las ventas")
    with c4, st.container(border=True):
        st.markdown("**Ventas por canal**")
        st.echarts_chart(charts.dona(datos["por_canal"], "canal"), height=320,
                         alt="Participación de cada canal de venta")

    with st.container(border=True):
        st.markdown("**Cuándo se vende: día de la semana y hora**")
        st.echarts_chart(charts.heatmap(datos["heatmap"]), height=340,
                         alt="Distribución de ventas según día de la semana y hora del día")

    with st.container(border=True):
        ultimas = datos["recientes"]
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown("**Últimas ventas**")
            st.download_button(
                "Descargar CSV",
                data=ultimas.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"ventas_{d0}_{d1}.csv",
                mime="text/csv",
                icon=":material/download:",
            )
        st.dataframe(
            ultimas, hide_index=True, alt="Últimas quince líneas de venta registradas",
            column_config={"ingreso": st.column_config.NumberColumn("Ingreso", format="dollar"),
                           "fecha": "Fecha", "region": "Región", "producto": "Producto",
                           "cantidad": "Cant.", "canal": "Canal", "cliente": "Cliente"},
        )


tablero(regiones, productos, d0, d1)
