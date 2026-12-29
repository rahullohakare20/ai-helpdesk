from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

from helpdesk.config import get_settings

MIGRATIONS = Path("migrations")


def connect(migrate: bool = True) -> psycopg.Connection:
    url = get_settings().database_url.get_secret_value()
    conn = psycopg.connect(url, autocommit=True)
    if migrate:
        for path in sorted(MIGRATIONS.glob("*.sql")):
            conn.execute(path.read_text(encoding="utf-8"))  # safe to run again
    register_vector(conn)  # lets us pass numpy arrays as vectors
    return conn
