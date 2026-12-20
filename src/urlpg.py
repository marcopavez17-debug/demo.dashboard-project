"""Construye un Engine SQLAlchemy con pg8000 a partir de cualquier URL Postgres (Neon o local)."""
import ssl

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url


def crear_engine_pg(url: str, **kwargs) -> Engine:
    u = make_url(url.strip())
    query = dict(u.query)
    sslmode = query.pop("sslmode", None)
    ssl_flag = str(query.pop("ssl_context", "")).lower()
    query.pop("channel_binding", None)
    query.pop("options", None)

    local = u.host in (None, "localhost", "127.0.0.1")
    connect_args = dict(kwargs.pop("connect_args", {}))
    if sslmode == "disable":
        connect_args["ssl_context"] = False
    elif (sslmode and sslmode != "disable") or ssl_flag in ("true", "1") or not local:
        connect_args["ssl_context"] = ssl.create_default_context()

    clean_url = u.set(drivername="postgresql+pg8000", query=query)
    return create_engine(clean_url, pool_pre_ping=True, connect_args=connect_args, **kwargs)
