"""Conexión a la base de datos.

Orden de búsqueda de la URL:
1. st.secrets["db"]["url"]  (Streamlit Cloud / .streamlit/secrets.toml)
2. variable de entorno DATABASE_URL (.env local)
"""
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from src.urlpg import crear_engine_pg

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _url() -> str:
    try:
        return st.secrets["db"]["url"]
    except (KeyError, FileNotFoundError):
        url = os.getenv("DATABASE_URL")
        if not url:
            st.error("No hay conexión configurada. Define DATABASE_URL en .env o [db].url en secrets.")
            st.stop()
        return url


@st.cache_resource
def get_engine():
    return crear_engine_pg(_url(), pool_size=3, max_overflow=2)
