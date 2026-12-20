"""Carga datos maestros y ~12 meses de ventas históricas ficticias.
Uso: python db/seed.py [n_ventas]   (por defecto 20000)"""
import random
import sys
from datetime import datetime, timedelta, timezone
from faker import Faker
from sqlalchemy import text
from common import get_engine, crear_venta

N_VENTAS = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
fake = Faker("es_CL")
random.seed(42)
Faker.seed(42)

REGIONES = ["Arica y Parinacota", "Valparaíso", "Metropolitana", "Biobío", "Los Lagos", "Antofagasta"]
REGION_PESOS = [3, 18, 45, 14, 8, 12]

CATALOGO = {
    "Electrónica": [("Audífonos Bluetooth", 29990, 14000), ("Cargador USB-C 65W", 19990, 8000),
                    ("Parlante Portátil", 39990, 19000), ("Smartwatch Fit", 59990, 31000),
                    ("Mouse Inalámbrico", 14990, 6000)],
    "Hogar": [("Aspiradora Robot", 159990, 95000), ("Lámpara LED Escritorio", 17990, 7000),
              ("Set de Sartenes", 34990, 16000), ("Cafetera Express", 79990, 42000)],
    "Oficina": [("Silla Ergonómica", 119990, 65000), ("Escritorio Ajustable", 189990, 110000),
                ("Cuaderno Ejecutivo", 4990, 1800), ("Organizador de Cables", 6990, 2200)],
    "Deportes": [("Mat de Yoga", 15990, 6500), ("Botella Térmica", 12990, 5000),
                 ("Mancuernas 10kg", 29990, 14000), ("Bicicleta Estática", 249990, 150000)],
    "Accesorios": [("Mochila Urbana", 34990, 15000), ("Billetera de Cuero", 19990, 8000),
                   ("Lentes de Sol", 24990, 9000)],
}


def hora_realista():
    # Más ventas entre 10 y 22 hs
    return random.choices(range(24), [1,1,1,1,1,1,2,3,4,6,8,8,8,7,7,7,8,9,10,10,9,7,4,2])[0]


def main():
    eng = get_engine()
    with eng.begin() as conn:
        for r in REGIONES:
            conn.execute(text("INSERT INTO regiones (nombre) VALUES (:n)"), {"n": r})
        for cat, prods in CATALOGO.items():
            cid = conn.execute(text("INSERT INTO categorias (nombre) VALUES (:n) RETURNING id"), {"n": cat}).scalar()
            for i, (nombre, precio, costo) in enumerate(prods, 1):
                conn.execute(text("""INSERT INTO productos (sku, nombre, categoria_id, precio_lista, costo)
                                     VALUES (:s,:n,:c,:p,:co)"""),
                             dict(s=f"{cat[:3].upper()}-{i:03d}", n=nombre, c=cid, p=precio, co=costo))

        reg_ids = [r[0] for r in conn.execute(text("SELECT id FROM regiones ORDER BY id"))]
        for rid in reg_ids:
            for _ in range(3):
                conn.execute(text("INSERT INTO vendedores (nombre, region_id) VALUES (:n,:r)"),
                             dict(n=fake.name(), r=rid))
        for _ in range(600):
            conn.execute(text("INSERT INTO clientes (nombre, email, region_id) VALUES (:n,:e,:r)"),
                         dict(n=fake.name(), e=fake.unique.email(),
                              r=random.choices(reg_ids, REGION_PESOS)[0]))

        clientes = [tuple(r) for r in conn.execute(text("SELECT id, region_id FROM clientes"))]
        vendedores = [tuple(r) for r in conn.execute(text("SELECT id, region_id FROM vendedores"))]
        productos = [tuple(r) for r in conn.execute(text("SELECT id, precio_lista FROM productos"))]

        ahora = datetime.now(timezone.utc)
        for n in range(N_VENTAS):
            dias = int(random.triangular(0, 365, 0))
            f = ahora - timedelta(days=dias)
            if f.weekday() < 5 and random.random() < 0.25:
                continue
            f = f.replace(hour=hora_realista(), minute=random.randint(0, 59), second=random.randint(0, 59))
            if f > ahora:
                f = ahora - timedelta(minutes=random.randint(1, 600))
            crear_venta(conn, f, clientes, vendedores, productos)
            if n % 2000 == 0:
                print(f"  {n}/{N_VENTAS}")
    print("Datos cargados.")


if __name__ == "__main__":
    main()
