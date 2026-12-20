import os
import random
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()


def get_engine():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise SystemExit("Falta DATABASE_URL (ver .env.example)")
    return create_engine(url, pool_pre_ping=True)


CANALES = ["Online", "Tienda", "Telefono", "Distribuidor"]
CANAL_PESOS = [45, 30, 10, 15]
PAGOS = ["Tarjeta", "Transferencia", "Efectivo", "Webpay"]
PAGO_PESOS = [35, 25, 10, 30]


def crear_venta(conn, fecha, clientes, vendedores, productos):
    """Inserta una venta con 1-4 ítems. Retorna el id.
    clientes: [(id, region_id)], vendedores: [(id, region_id)],
    productos: [(id, precio_lista)]"""
    cli_id, region_id = random.choice(clientes)
    vend = [v[0] for v in vendedores if v[1] == region_id] or [None]
    items = random.sample(productos, random.randint(1, min(4, len(productos))))

    venta_id = conn.execute(text("""
        INSERT INTO ventas (fecha_hora, cliente_id, vendedor_id, region_id, canal, estado, medio_pago)
        VALUES (:f, :c, :v, :r, :canal, :estado, :pago) RETURNING id
    """), dict(
        f=fecha, c=cli_id, v=random.choice(vend), r=region_id,
        canal=random.choices(CANALES, CANAL_PESOS)[0],
        estado=random.choices(["completada", "pendiente", "cancelada"], [92, 4, 4])[0],
        pago=random.choices(PAGOS, PAGO_PESOS)[0],
    )).scalar()

    total = 0
    for prod_id, precio in items:
        cant = random.choices([1, 2, 3, 5, 10], [55, 25, 10, 7, 3])[0]
        desc = random.choice([0, 0, 0, 5, 10, 15])
        total += float(precio) * cant * (1 - desc / 100)
        conn.execute(text("""
            INSERT INTO venta_items (venta_id, producto_id, cantidad, precio_unitario, descuento)
            VALUES (:v, :p, :c, :pr, :d)
        """), dict(v=venta_id, p=prod_id, c=cant, pr=precio, d=desc))
    conn.execute(text("UPDATE ventas SET total=:t WHERE id=:i"), dict(t=round(total, 2), i=venta_id))
    return venta_id
