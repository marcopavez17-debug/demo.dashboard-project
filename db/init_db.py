"""Crea el esquema de tablas, índices y vista (sin borrar datos existentes)."""
from pathlib import Path
from sqlalchemy import text
from common import get_engine

sql = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
with get_engine(direct=True).begin() as conn:
    conn.execute(text(sql))
print("Esquema verificado/creado correctamente.")
