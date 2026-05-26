import psycopg2.extras
from fastapi import APIRouter, Depends
from sreality.api.db import get_db
from sreality.api.schemas import CitiesResponse

router = APIRouter()


@router.get("/", response_model=CitiesResponse)
def get_cities(conn=Depends(get_db)):
    query = """
        SELECT DISTINCT city
        FROM g_map_data
        WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM g_map_data)
          AND city IS NOT NULL
        ORDER BY city
    """
    with conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()

    return CitiesResponse(cities=[r[0] for r in rows])
