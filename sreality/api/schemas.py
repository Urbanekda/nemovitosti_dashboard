from pydantic import BaseModel, ConfigDict


class ListingPoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hash_id: int
    city: str | None = None
    district: str | None = None
    disposition: str | None = None
    size_m2: int | None = None
    listing_type: str | None = None
    price: float | None = None
    price_per_sqm: float | None = None
    gps_lat: float | None = None
    gps_lon: float | None = None
    listing_url: str | None = None


class ListingsResponse(BaseModel):
    items: list[ListingPoint]
    snapshot_date: str


class CitiesResponse(BaseModel):
    cities: list[str]


class PriceRangeResponse(BaseModel):
    min_price_per_sqm: float
    max_price_per_sqm: float
    quantiles: list[float]  # [p20, p40, p60, p80] for map color scale
