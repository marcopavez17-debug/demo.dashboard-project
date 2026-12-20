"""Crea el esquema (borra y recrea las tablas)."""
from pathlib import Path
from sqlalchemy import text
from common import get_engine

sql = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
with get_engine().begin() as conn:
    conn.execute(text(sql))
print("Esquema creado correctamente.")
