from typing import Optional
import psycopg2.extras
from fastapi import APIRouter, Depends, Query
from sreality.api.db import get_db
from sreality.api.schemas import OpportunityItem, OpportunitiesResponse

router = APIRouter()


@router.get("/", response_model=OpportunitiesResponse)
def get_opportunities(
    cities: list[str] = Query(default=[]),
    districts: list[str] = Query(default=[]),
    min_score: Optional[float] = None,
    dispositions: list[str] = Query(default=[]),
    max_days_on_market: Optional[int] = None,
    conn=Depends(get_db),
):
    conditions = [
        "snapshot_date = (SELECT MAX(snapshot_date) FROM g_value_scores)",
        "value_score IS NOT NULL",
    ]
    params: list = []

    if cities:
        conditions.append("city = ANY(%s)")
        params.append(cities)
    if districts:
        conditions.append("district = ANY(%s)")
        params.append(districts)
    if min_score is not None:
        conditions.append("value_score >= %s")
        params.append(min_score)
    if dispositions:
        conditions.append("disposition = ANY(%s)")
        params.append(dispositions)
    if max_days_on_market is not None:
        conditions.append("days_on_market <= %s")
        params.append(max_days_on_market)

    where = " AND ".join(conditions)
    query = f"""
        SELECT
            hash_id, city, district, disposition, size_m2,
            price, price_per_sqm, listing_url, days_on_market,
            price_score, nearby_score, trend_score,
            freshness_score, disposition_score, value_score,
            snapshot_date
        FROM g_value_scores
        WHERE {where}
        ORDER BY value_score DESC
        LIMIT 200
    """

    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(query, params)
        rows = cur.fetchall()

    if not rows:
        return OpportunitiesResponse(items=[], snapshot_date="")

    snapshot_date = str(rows[0]["snapshot_date"])
    items = [OpportunityItem(**dict(r)) for r in rows]
    return OpportunitiesResponse(items=items, snapshot_date=snapshot_date)
