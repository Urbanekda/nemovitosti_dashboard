from typing import Optional
import psycopg2.extras
from fastapi import APIRouter, Depends, Query
from sreality.api.db import get_db
from sreality.api.schemas import ListingPoint, ListingsResponse

router = APIRouter()


@router.get("/", response_model=ListingsResponse)
def get_listings(
    cities: list[str] = Query(default=[]),
    districts: list[str] = Query(default=[]),
    min_ppsqm: Optional[float] = None,
    max_ppsqm: Optional[float] = None,
    conn=Depends(get_db),
):
    conditions = [
        "snapshot_date = (SELECT MAX(snapshot_date) FROM g_map_data)",
        "gps_lat IS NOT NULL",
        "gps_lon IS NOT NULL",
    ]
    params: list = []

    if cities:
        conditions.append("city = ANY(%s)")
        params.append(cities)
    if districts:
        conditions.append("district = ANY(%s)")
        params.append(districts)
    if min_ppsqm is not None:
        conditions.append("price_per_sqm >= %s")
        params.append(min_ppsqm)
    if max_ppsqm is not None:
        conditions.append("price_per_sqm <= %s")
        params.append(max_ppsqm)

    where = " AND ".join(conditions)
    query = f"""
        SELECT hash_id, city, district, disposition, size_m2, listing_type,
               price, price_per_sqm, gps_lat, gps_lon, listing_url, snapshot_date
        FROM g_map_data
        WHERE {where}
    """

    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(query, params)
        rows = cur.fetchall()

    if not rows:
        return ListingsResponse(items=[], snapshot_date="")

    snapshot_date = str(rows[0]["snapshot_date"])
    items = [ListingPoint(**dict(r)) for r in rows]

    return ListingsResponse(items=items, snapshot_date=snapshot_date)
