from fastapi import APIRouter, Depends
from sreality.api.db import get_db
from sreality.api.schemas import PriceRangeResponse

router = APIRouter()


@router.get("/", response_model=PriceRangeResponse)
def get_price_range(conn=Depends(get_db)):
    query = """
        SELECT
            MIN(price_per_sqm)                                              AS min_ppsqm,
            MAX(price_per_sqm)                                              AS max_ppsqm,
            PERCENTILE_CONT(0.2) WITHIN GROUP (ORDER BY price_per_sqm)     AS p20,
            PERCENTILE_CONT(0.4) WITHIN GROUP (ORDER BY price_per_sqm)     AS p40,
            PERCENTILE_CONT(0.6) WITHIN GROUP (ORDER BY price_per_sqm)     AS p60,
            PERCENTILE_CONT(0.8) WITHIN GROUP (ORDER BY price_per_sqm)     AS p80
        FROM g_map_data
        WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM g_map_data)
          AND price_per_sqm IS NOT NULL
    """
    with conn.cursor() as cur:
        cur.execute(query)
        row = cur.fetchone()

    if not row or row[0] is None:
        return PriceRangeResponse(min_price_per_sqm=0, max_price_per_sqm=0, quantiles=[0, 0, 0, 0])

    min_p, max_p, p20, p40, p60, p80 = row
    return PriceRangeResponse(
        min_price_per_sqm=float(min_p),
        max_price_per_sqm=float(max_p),
        quantiles=[float(p20), float(p40), float(p60), float(p80)],
    )
