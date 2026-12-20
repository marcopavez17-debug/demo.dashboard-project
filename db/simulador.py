"""Simula ventas en vivo.
Uso: python db/simulador.py            -> bucle continuo (1 venta cada 2-5 s)
     python db/simulador.py --lote 20  -> inserta 20 ventas y termina (útil para GitHub Actions)"""
import argparse
import random
import time
from datetime import datetime, timezone
from sqlalchemy import text
from common import get_engine, crear_venta

ap = argparse.ArgumentParser()
ap.add_argument("--lote", type=int, default=0)
args = ap.parse_args()

eng = get_engine()
with eng.connect() as c:
    clientes = [tuple(r) for r in c.execute(text("SELECT id, region_id FROM clientes"))]
    vendedores = [tuple(r) for r in c.execute(text("SELECT id, region_id FROM vendedores"))]
    productos = [tuple(r) for r in c.execute(text("SELECT id, precio_lista FROM productos"))]


def una():
    with eng.begin() as conn:
        vid = crear_venta(conn, datetime.now(timezone.utc), clientes, vendedores, productos)
    print(f"Venta #{vid} registrada")


if args.lote:
    for _ in range(args.lote):
        una()
else:
    while True:
        una()
        time.sleep(random.uniform(2, 5))
