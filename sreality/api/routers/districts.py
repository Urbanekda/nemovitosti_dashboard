from fastapi import APIRouter, Depends, Query
from sreality.api.db import get_db
from sreality.api.schemas import DistrictsResponse

router = APIRouter()


@router.get("/", response_model=DistrictsResponse)
def get_districts(
    cities: list[str] = Query(default=[]),
    conn=Depends(get_db),
):
    conditions = [
        "snapshot_date = (SELECT MAX(snapshot_date) FROM g_map_data)",
        "district IS NOT NULL",
    ]
    params: list = []

    if cities:
        conditions.append("city = ANY(%s)")
        params.append(cities)

    where = " AND ".join(conditions)
    query = f"SELECT DISTINCT district FROM g_map_data WHERE {where} ORDER BY district"

    with conn.cursor() as cur:
        cur.execute(query, params)
        rows = cur.fetchall()

    return DistrictsResponse(districts=[r[0] for r in rows])
