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


class DistrictsResponse(BaseModel):
    districts: list[str]


class PriceRangeResponse(BaseModel):
    min_price_per_sqm: float
    max_price_per_sqm: float


class PipelineStatus(BaseModel):
    status: str  # idle | running | done | error
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None


class OpportunityItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    hash_id: int
    city: str | None = None
    district: str | None = None
    disposition: str | None = None
    size_m2: int | None = None
    price: float | None = None
    price_per_sqm: float | None = None
    listing_url: str | None = None
    days_on_market: int | None = None
    price_score: float | None = None
    nearby_score: float | None = None
    trend_score: float | None = None
    freshness_score: float | None = None
    disposition_score: float | None = None
    value_score: float | None = None


class OpportunitiesResponse(BaseModel):
    items: list[OpportunityItem]
    snapshot_date: str
