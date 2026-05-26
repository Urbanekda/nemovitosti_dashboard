from typing import Generator
from sreality.helpers.helpers import get_connection


def get_db() -> Generator:
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()
