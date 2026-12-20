"""Carga datos maestros y ~12 meses de ventas históricas ficticias por lotes rápidos.
Uso: python db/seed.py [n_ventas]   (por defecto 12000)"""
import random
import sys
from datetime import datetime, timedelta, timezone
from faker import Faker
from sqlalchemy import MetaData, Table, insert, text
from common import CANALES, CANAL_PESOS, PAGOS, PAGO_PESOS, get_engine

N_VENTAS = int(sys.argv[1]) if len(sys.argv) > 1 else 12000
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
    return random.choices(range(24), [1,1,1,1,1,1,2,3,4,6,8,8,8,7,7,7,8,9,10,10,9,7,4,2])[0]


def _lotes(seq, tam=500):
    for i in range(0, len(seq), tam):
        yield seq[i:i + tam]


def main():
    eng = get_engine(direct=True)
    meta = MetaData()
    t_regiones = Table("regiones", meta, autoload_with=eng)
    t_categorias = Table("categorias", meta, autoload_with=eng)
    t_productos = Table("productos", meta, autoload_with=eng)
    t_vendedores = Table("vendedores", meta, autoload_with=eng)
    t_clientes = Table("clientes", meta, autoload_with=eng)
    t_ventas = Table("ventas", meta, autoload_with=eng)
    t_items = Table("venta_items", meta, autoload_with=eng)

    with eng.begin() as conn:
        existentes = conn.execute(text("SELECT COUNT(*) FROM ventas")).scalar()
        if existentes and existentes > 0:
            print(f"La base ya contiene {existentes} ventas. No se duplicaron datos.")
            return

        if not conn.execute(text("SELECT COUNT(*) FROM regiones")).scalar():
            conn.execute(insert(t_regiones).values([{"nombre": r} for r in REGIONES]))

        if not conn.execute(text("SELECT COUNT(*) FROM categorias")).scalar():
            conn.execute(insert(t_categorias).values([{"nombre": c} for c in CATALOGO]))
            cat_map = dict(conn.execute(text("SELECT nombre, id FROM categorias")).fetchall())
            prods_rows = []
            for cat, prods in CATALOGO.items():
                for i, (nombre, precio, costo) in enumerate(prods, 1):
                    prods_rows.append({
                        "sku": f"{cat[:3].upper()}-{i:03d}",
                        "nombre": nombre,
                        "categoria_id": cat_map[cat],
                        "precio_lista": precio,
                        "costo": costo,
                    })
            conn.execute(insert(t_productos).values(prods_rows))

        reg_ids = [r[0] for r in conn.execute(text("SELECT id FROM regiones ORDER BY id"))]
        if not conn.execute(text("SELECT COUNT(*) FROM vendedores")).scalar():
            vend_rows = [{"nombre": fake.name(), "region_id": rid} for rid in reg_ids for _ in range(3)]
            conn.execute(insert(t_vendedores).values(vend_rows))

        if not conn.execute(text("SELECT COUNT(*) FROM clientes")).scalar():
            cli_rows = [
                {"nombre": fake.name(), "email": fake.unique.email(),
                 "region_id": random.choices(reg_ids, REGION_PESOS)[0]}
                for _ in range(600)
            ]
            conn.execute(insert(t_clientes).values(cli_rows))

        clientes = [tuple(r) for r in conn.execute(text("SELECT id, region_id FROM clientes"))]
        vendedores = [tuple(r) for r in conn.execute(text("SELECT id, region_id FROM vendedores"))]
        productos = [(r[0], float(r[1])) for r in conn.execute(text("SELECT id, precio_lista FROM productos"))]
        vend_por_region = {
            rid: [v[0] for v in vendedores if v[1] == rid] or [None]
            for rid in reg_ids
        }

        ahora = datetime.now(timezone.utc)
        next_id = (conn.execute(text("SELECT COALESCE(MAX(id), 0) FROM ventas")).scalar() or 0) + 1
        ventas_rows = []
        items_rows = []

        for _ in range(N_VENTAS):
            dias = int(random.triangular(0, 365, 0))
            f = ahora - timedelta(days=dias)
            if f.weekday() < 5 and random.random() < 0.25:
                continue
            f = f.replace(hour=hora_realista(), minute=random.randint(0, 59), second=random.randint(0, 59))
            if f > ahora:
                f = ahora - timedelta(minutes=random.randint(1, 600))

            cli_id, region_id = random.choice(clientes)
            elegidos = random.sample(productos, random.randint(1, min(4, len(productos))))
            vid = next_id
            next_id += 1

            total = 0.0
            for prod_id, precio in elegidos:
                cant = random.choices([1, 2, 3, 5, 10], [55, 25, 10, 7, 3])[0]
                desc = random.choice([0, 0, 0, 5, 10, 15])
                total += precio * cant * (1 - desc / 100)
                items_rows.append({
                    "venta_id": vid,
                    "producto_id": prod_id,
                    "cantidad": cant,
                    "precio_unitario": precio,
                    "descuento": desc,
                })

            ventas_rows.append({
                "id": vid,
                "fecha_hora": f,
                "cliente_id": cli_id,
                "vendedor_id": random.choice(vend_por_region[region_id]),
                "region_id": region_id,
                "canal": random.choices(CANALES, CANAL_PESOS)[0],
                "estado": random.choices(["completada", "pendiente", "cancelada"], [92, 4, 4])[0],
                "medio_pago": random.choices(PAGOS, PAGO_PESOS)[0],
                "total": round(total, 2),
            })

        print(f"Insertando {len(ventas_rows)} ventas y {len(items_rows)} ítems en lotes...", flush=True)
        for lote in _lotes(ventas_rows, 500):
            conn.execute(insert(t_ventas).values(lote))
        for lote in _lotes(items_rows, 1000):
            conn.execute(insert(t_items).values(lote))
        conn.execute(text("SELECT setval(pg_get_serial_sequence('ventas', 'id'), (SELECT MAX(id) FROM ventas))"))
    print("Datos cargados en la base de datos.")


if __name__ == "__main__":
    main()
