# db_connection.py
import os
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text

DB_USER = os.getenv("DB_USER", "odoo")
DB_PASS = os.getenv("DB_PASS", "dev")
DB_HOST = os.getenv("DB_HOST", "172.188.13.193")
DB_PORT = os.getenv("DB_PORT", "9832")
DB_NAME = os.getenv("DB_NAME", "dev-es")
DB_DRIVER = os.getenv("DB_DRIVER", "psycopg2")

DATABASE_URL = f"postgresql+{DB_DRIVER}://{DB_USER}:{quote_plus(DB_PASS)}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

_engine = None

def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            connect_args={}
        )
    return _engine

def read_sql_file(path: str) -> str:
    with open(path, "r") as f:
        return f.read()
