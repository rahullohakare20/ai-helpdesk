from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from helpdesk.config import get_settings

SCHEMA = Path("migrations/001_chunks.sql")


def connect() -> psycopg.Connection:
    url = get_settings().database_url.get_secret_value()
    conn = psycopg.connect(url, autocommit=True)
    conn.execute(SCHEMA.read_text(encoding="utf-8"))  # safe to run again
    register_vector(conn)  # lets us pass numpy arrays as vectors
    return conn 