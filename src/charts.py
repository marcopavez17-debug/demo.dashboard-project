"""Opciones ECharts para st.echarts_chart (los datos van en dataset.source)."""
import pandas as pd

DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
FMT = "$%,d"


def linea_tiempo(df: pd.DataFrame) -> dict:
    return {
        "tooltip": {"trigger": "axis", "valueFormatter": FMT},
        "dataset": {"source": df},
        "xAxis": {"type": "time"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "dataZoom": [{"type": "inside"}, {"type": "slider"}],
        "series": [{"type": "line", "showSymbol": False, "areaStyle": {"opacity": 0.15},
                    "encode": {"x": "fecha", "y": "ingreso"}, "name": "Ventas"}],
    }


def barras_horizontales(df: pd.DataFrame, categoria: str) -> dict:
    return {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": FMT},
        "grid": {"left": 8, "right": 24, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "yAxis": {"type": "category", "inverse": True},
        "series": [{"type": "bar", "encode": {"x": "ingreso", "y": categoria}, "name": "Ventas"}],
    }


def dona(df: pd.DataFrame, categoria: str) -> dict:
    return {
        "tooltip": {"trigger": "item", "valueFormatter": FMT},
        "legend": {"bottom": 0},
        "dataset": {"source": df},
        "series": [{"type": "pie", "radius": ["45%", "70%"], "center": ["50%", "45%"],
                    "encode": {"itemName": categoria, "value": "ingreso"},
                    "label": {"formatter": "{d}%"}}],
    }


def heatmap(df: pd.DataFrame) -> dict:
    d = df.assign(dia=df["dia"].map(lambda i: DIAS[i - 1]), hora=df["hora"].map(lambda h: f"{h:02d}"))
    return {
        "tooltip": {"valueFormatter": FMT},
        "grid": {"left": 8, "right": 16, "top": 8, "bottom": 56, "containLabel": True},
        "dataset": {"source": d[["hora", "dia", "ingreso"]]},
        "xAxis": {"type": "category", "data": [f"{h:02d}" for h in range(24)], "name": "Hora"},
        "yAxis": {"type": "category", "data": DIAS, "inverse": True},
        "visualMap": {"min": 0, "max": float(d["ingreso"].max()) if len(d) else 1,
                      "dimension": "ingreso", "calculable": True, "orient": "horizontal",
                      "left": "center", "bottom": 0, "formatter": "compact"},
        "series": [{"type": "heatmap", "encode": {"x": "hora", "y": "dia", "value": "ingreso"}}],
    }
