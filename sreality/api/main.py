import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sreality.api.routers import listings, cities, districts, price_range, opportunities, pipeline

app = FastAPI(title="Sreality API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(listings.router, prefix="/api/listings")
app.include_router(cities.router, prefix="/api/cities")
app.include_router(districts.router, prefix="/api/districts")
app.include_router(price_range.router, prefix="/api/price-range")
app.include_router(opportunities.router, prefix="/api/opportunities")
app.include_router(pipeline.router, prefix="/api/pipeline")


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("sreality.api.main:app", host="0.0.0.0", port=8000, reload=False)
