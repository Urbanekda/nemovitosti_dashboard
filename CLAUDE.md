# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A data application that ingests real-estate data from a major czech marketplace (sreality.cz), conducts transformations and displays interactive real-time plotly dashboard.

## Data Flow

Data is ingested via a scrapy-based API scraper. Then the data is saved into a PostgreSQL database.

Our bronze table (`sreality`) holds raw data and implements SCD2 historization. Transformations and cleaning steps are applied between bronze and silver layer. Clean and normalized data is stored in silver tables.

Upon the silver tables, gold reporting data marts are computed. These data marts represent analytical usecases and are later used by the dashboard module to display interactive visualizations in a web application.

## Rationale and usecases

The point of this app is to get a high-level overview of the czech real-estate market. Display real-time data, compute best deals and act upon them quickly.

## Running the application

### Infrastructure
```bash
docker-compose up -d        # start PostgreSQL + pgadmin + api + frontend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd frontend && npm install
```

### Pipeline steps (run from project root)
```bash
scrapy crawl sreality                              # 1. Scrape → bronze table
.venv/bin/python -m sreality.data_pipelines.silver           # 2. Bronze → silver tables
.venv/bin/python -m sreality.data_pipelines.gold             # 3. Silver → gold tables
.venv/bin/python -m sreality.data_pipelines.orchestration    # run all 3 steps in sequence
```

### Local development (two terminals)
```bash
# Terminal 1 — API
.venv/bin/uvicorn sreality.api.main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend && npm run dev   # Vite on :5173, proxies /api/* to :8000
```

### Production (Docker)
```bash
docker-compose build api frontend
docker-compose up -d
# App: http://localhost:3000   API: http://localhost:8000
```

## Architecture

### Layer structure
| Layer | Table(s) | Key |
|---|---|---|
| Bronze | `sreality` | `(hash_id, start_date)` |
| Silver (sale) | `s_listings_sale` | `(hash_id, start_date)` |
| Silver (rental) | `s_listings_rental` | `(hash_id, start_date)` |
| Gold | 8 `g_*` tables | varies, all include `snapshot_date` |

All layers use SCD2: `end_date IS NULL` means the record is currently active; expired records get `end_date = CURRENT_DATE`.

### Module layout
- `sreality/spiders/sreality_spider.py` — Scrapy spider hitting the public API (`/api/cs/v2/estates`). Splits scraping into 15 category×type combos to bypass the API's ~60-page limit.
- `sreality/pipelines.py` — Scrapy item pipelines: `ValidationPipeline` → `CountVerificationPipeline` → `PostgreSQLPipeline` (default). Switch pipelines in `sreality/settings.py → ITEM_PIPELINES`.
- `sreality/data_pipelines/silver.py` — Incremental bronze→silver transform. Fetches only rows with `action='new'` (not yet in silver) or `action='expire'` (bronze expired today). Splits into `s_listings_sale` (Prodej) and `s_listings_rental` (Pronájem). Applies DQ checks and IQR price outlier removal.
- `sreality/data_pipelines/gold.py` — Builds 8 gold tables from the active sale silver records. Idempotent: re-running on the same day updates rather than duplicates today's snapshot.
- `sreality/api/` — FastAPI backend. Three GET endpoints: `/api/listings` (SQL-filtered rows from `g_map_data`), `/api/cities`, `/api/price-range` (includes P20–P80 quantiles via PostgreSQL `PERCENTILE_CONT` for map color scale). No pandas — all filtering is parameterized SQL.
- `frontend/` — React + TypeScript + Vite + Tailwind CSS dashboard. Map: react-map-gl + MapLibre GL with CartoDB Dark Matter basemap; circle color is a MapLibre `step` expression on `price_per_sqm` (GPU-rendered). Histogram: Recharts BarChart with manual 40-bin bucketing.
- `sreality/cleaning/cleaning.py` — `run_dq_checks` (null audit + dedup assertion) and `remove_price_outliers` (IQR per listing_type).
- `sreality/helpers/helpers.py` — `get_connection()`, DDL helpers for silver tables, and `fetch_incremental()` SQL.

### Gold tables
`g_district_sale_prices`, `g_listing_type_proportions`, `g_district_stats`, `g_district_price_per_sqm`, `g_company_stats`, `g_disposition_distribution`, `g_map_data`, `g_best_deals`. All keyed with `snapshot_date` to track changes over time.

### Environment variables (`.env`)
```
POSTGRES_USER=
POSTGRES_PASSWORD=
POSTGRES_DB=
POSTGRES_HOST=        # defaults to localhost; set to 'db' inside Docker
POSTGRES_PORT=        # defaults to 5432
PGADMIN_DEFAULT_EMAIL=
PGADMIN_DEFAULT_PASSWORD=
CSV_OUTPUT_DIR=       # optional, for CSVPipeline
CSV_FILENAME=         # optional, for CSVPipeline
```
