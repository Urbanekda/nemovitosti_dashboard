from fastapi import APIRouter, Depends
from sreality.api.db import get_db
from sreality.api.schemas import PriceRangeResponse

router = APIRouter()


@router.get("/", response_model=PriceRangeResponse)
def get_price_range(conn=Depends(get_db)):
    query = """
        SELECT MIN(price_per_sqm), MAX(price_per_sqm)
        FROM g_map_data
        WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM g_map_data)
          AND price_per_sqm IS NOT NULL
    """
    with conn.cursor() as cur:
        cur.execute(query)
        row = cur.fetchone()

    if not row or row[0] is None:
        return PriceRangeResponse(min_price_per_sqm=0, max_price_per_sqm=0)

    min_p, max_p = row
    return PriceRangeResponse(min_price_per_sqm=float(min_p), max_price_per_sqm=float(max_p))
