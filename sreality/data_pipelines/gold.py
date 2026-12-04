"""
Silver-to-gold transformation for sreality listings.

Reads from the silver `s_listings` table, computes aggregations for
analytics and reporting, and writes results to gold tables.

Gold tables (all keyed with snapshot_date to track changes over time):
    g_district_sale_prices     — median sale price per district (Prodej only)
    g_listing_type_proportions — share of each listing type in the full dataset
    g_district_stats           — listing count and size stats per district
    g_district_price_per_sqm   — median/avg price per m² per district × type
    g_company_stats            — listing counts per real-estate company
    g_disposition_distribution — disposition mix per district
    g_map_data                 — lat/lon enriched listings for map visualizations
    g_best_deals               — sale listings ranked by discount vs district median

Run from project root:
    python -m sreality.gold
"""

import logging
from datetime import date

import pandas as pd
import psycopg2
from decouple import config
from sreality.helpers.helpers import get_connection

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# DDL: Create gold tables
# --------------------------------------------------------------------------- #

def create_gold_tables(conn) -> None:
    """Create all gold layer tables if they do not already exist."""
    ddl_statements = [
        # 1. Median sale price per district (Prodej only)
        """
        CREATE TABLE IF NOT EXISTS g_district_sale_prices (
            city            TEXT    NOT NULL,
            district        TEXT    NOT NULL,
            median_price    NUMERIC,
            listing_count   INTEGER,
            snapshot_date   DATE    NOT NULL,
            PRIMARY KEY (city, district, snapshot_date)
        )
        """,
        # 2. Proportion of each listing type (Prodej / Pronájem / Aukce)
        """
        CREATE TABLE IF NOT EXISTS g_listing_type_proportions (
            listing_type    TEXT    NOT NULL,
            listing_count   INTEGER,
            proportion      NUMERIC,
            snapshot_date   DATE    NOT NULL,
            PRIMARY KEY (listing_type, snapshot_date)
        )
        """,
        # 3. Listing count and size stats per district
        """
        CREATE TABLE IF NOT EXISTS g_district_stats (
            city            TEXT    NOT NULL,
            district        TEXT    NOT NULL,
            total_listings  INTEGER,
            avg_size_m2     NUMERIC,
            min_size_m2     INTEGER,
            max_size_m2     INTEGER,
            snapshot_date   DATE    NOT NULL,
            PRIMARY KEY (city, district, snapshot_date)
        )
        """,
        # 4. Median / average price per m² per district × listing type
        """
        CREATE TABLE IF NOT EXISTS g_district_price_per_sqm (
            city                    TEXT    NOT NULL,
            district                TEXT    NOT NULL,
            listing_type            TEXT    NOT NULL,
            median_price_per_sqm    NUMERIC,
            avg_price_per_sqm       NUMERIC,
            listing_count           INTEGER,
            snapshot_date           DATE    NOT NULL,
            PRIMARY KEY (city, district, listing_type, snapshot_date)
        )
        """,
        # 5. Listing count per company
        """
        CREATE TABLE IF NOT EXISTS g_company_stats (
            company_name    TEXT    NOT NULL,
            total_listings  INTEGER,
            sale_count      INTEGER,
            rental_count    INTEGER,
            auction_count   INTEGER,
            snapshot_date   DATE    NOT NULL,
            PRIMARY KEY (company_name, snapshot_date)
        )
        """,
        # 6. Disposition mix per district
        """
        CREATE TABLE IF NOT EXISTS g_disposition_distribution (
            city            TEXT    NOT NULL,
            district        TEXT    NOT NULL,
            disposition     TEXT    NOT NULL,
            listing_count   INTEGER,
            proportion      NUMERIC,
            snapshot_date   DATE    NOT NULL,
            PRIMARY KEY (city, district, disposition, snapshot_date)
        )
        """,
        # 7. GPS-enriched listings for map visualizations
        """
        CREATE TABLE IF NOT EXISTS g_map_data (
            hash_id         BIGINT  NOT NULL,
            city            TEXT,
            district        TEXT,
            disposition     TEXT,
            size_m2         INTEGER,
            listing_type    TEXT,
            price           NUMERIC,
            price_per_sqm   NUMERIC,
            gps_lat         DOUBLE PRECISION,
            gps_lon         DOUBLE PRECISION,
            listing_url     TEXT,
            snapshot_date   DATE    NOT NULL,
            PRIMARY KEY (hash_id, snapshot_date)
        )
        """,
        # 8. Best deals: sale listings ranked vs district median price/m²
        """
        CREATE TABLE IF NOT EXISTS g_best_deals (
            hash_id                         BIGINT  NOT NULL,
            city                            TEXT,
            district                        TEXT,
            disposition                     TEXT,
            size_m2                         INTEGER,
            price                           NUMERIC,
            price_per_sqm                   NUMERIC,
            district_median_price_per_sqm   NUMERIC,
            deal_score                      NUMERIC,
            rank_in_district                INTEGER,
            listing_url                     TEXT,
            snapshot_date                   DATE    NOT NULL,
            PRIMARY KEY (hash_id, snapshot_date)
        )
        """,
        # 9. Value scores: composite 0-100 opportunity score per listing
        """
        CREATE TABLE IF NOT EXISTS g_value_scores (
            hash_id             BIGINT  NOT NULL,
            city                TEXT,
            district            TEXT,
            disposition         TEXT,
            size_m2             INTEGER,
            price               NUMERIC,
            price_per_sqm       NUMERIC,
            listing_url         TEXT,
            days_on_market      INTEGER,
            price_score         NUMERIC,
            nearby_score        NUMERIC,
            trend_score         NUMERIC,
            freshness_score     NUMERIC,
            disposition_score   NUMERIC,
            value_score         NUMERIC,
            snapshot_date       DATE    NOT NULL,
            PRIMARY KEY (hash_id, snapshot_date)
        )
        """,
    ]
    with conn.cursor() as cur:
        for ddl in ddl_statements:
            cur.execute(ddl)
    conn.commit()
    logger.info("Gold tables created/verified (9 tables)")


# --------------------------------------------------------------------------- #
# Fetch from silver
# --------------------------------------------------------------------------- #

def fetch_from_silver(conn) -> pd.DataFrame:
    """Read active sale silver rows not yet reflected in today's gold snapshot.

    Only processes s_listings_sale (sales focus per reporting requirements).
    Filters to currently active records (end_date IS NULL).
    Returns an empty DataFrame when today's snapshot is already fully populated.
    """
    query = """
        SELECT
            s.hash_id,
            s.city,
            s.district,
            s.disposition,
            s.size,
            s.listing_type,
            s.listing_url,
            s.price,
            s.gps_lat,
            s.gps_lon,
            s.company_name,
            s.date_added
        FROM s_listings_sale s
        WHERE s.disposition IS NOT NULL
        AND s.end_date IS NULL
        AND NOT EXISTS (
            SELECT 1 FROM g_district_stats g
            WHERE g.snapshot_date = CURRENT_DATE
                )
    """
    df = pd.read_sql(query, conn)
    logger.info("Fetched %d active sale silver rows for gold processing", len(df))
    return df


# --------------------------------------------------------------------------- #
# Transformations
# --------------------------------------------------------------------------- #

def _district_df(df: pd.DataFrame) -> pd.DataFrame:
    """Return rows that have both city and district (required for district-level PKs)."""
    return df[df["city"].notna() & df["district"].notna()].copy()


def transform_district_sale_prices(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """Median absolute sale price per city district (listing_type='Prodej' only)."""
    base = _district_df(df)
    sale_df = base[
        (base["listing_type"] == "Prodej") &
        base["price"].notna() &
        (base["price"] > 0)
    ]
    result = (
        sale_df.groupby(["city", "district"])
        .agg(
            median_price=("price", "median"),
            listing_count=("hash_id", "count"),
        )
        .reset_index()
    )
    result["median_price"] = result["median_price"].round(2)
    result["snapshot_date"] = snapshot_date
    logger.info("District sale prices: %d district rows", len(result))
    return result


def transform_listing_type_proportions(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """Share of each listing type across all listings."""
    total = len(df)
    result = (
        df[df["listing_type"].notna()]
        .groupby("listing_type")
        .agg(listing_count=("hash_id", "count"))
        .reset_index()
    )
    result["proportion"] = (result["listing_count"] / total).round(4)
    result["snapshot_date"] = snapshot_date
    logger.info("Listing type proportions: %d types", len(result))
    return result


def transform_district_stats(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """Listing count and size statistics per city district."""
    base = _district_df(df)
    size_df = base[base["size"].notna() & (base["size"] > 0)]

    counts = (
        base.groupby(["city", "district"])
        .agg(total_listings=("hash_id", "count"))
        .reset_index()
    )
    size_stats = (
        size_df.groupby(["city", "district"])
        .agg(
            avg_size_m2=("size", "mean"),
            min_size_m2=("size", "min"),
            max_size_m2=("size", "max"),
        )
        .reset_index()
    )
    result = counts.merge(size_stats, on=["city", "district"], how="left")
    result["avg_size_m2"] = result["avg_size_m2"].round(2)
    result["min_size_m2"] = result["min_size_m2"].astype("Int64")
    result["max_size_m2"] = result["max_size_m2"].astype("Int64")
    result["snapshot_date"] = snapshot_date
    logger.info("District stats: %d district rows", len(result))
    return result


def transform_district_price_per_sqm(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """Median and average price per m² per district and listing type."""
    base = _district_df(df)
    valid_df = base[
        base["price"].notna() & (base["price"] > 0) &
        base["size"].notna() & (base["size"] > 0) &
        base["listing_type"].notna()
    ].copy()
    valid_df["price_per_sqm"] = valid_df["price"] / valid_df["size"]

    result = (
        valid_df.groupby(["city", "district", "listing_type"])
        .agg(
            median_price_per_sqm=("price_per_sqm", "median"),
            avg_price_per_sqm=("price_per_sqm", "mean"),
            listing_count=("hash_id", "count"),
        )
        .reset_index()
    )
    result["median_price_per_sqm"] = result["median_price_per_sqm"].round(2)
    result["avg_price_per_sqm"] = result["avg_price_per_sqm"].round(2)
    result["snapshot_date"] = snapshot_date
    logger.info("District price per sqm: %d rows", len(result))
    return result


def transform_company_stats(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """Total and per-type listing counts per real-estate company."""
    company_df = df[df["company_name"].notna()].copy()

    result = (
        company_df.groupby("company_name")
        .agg(total_listings=("hash_id", "count"))
        .reset_index()
    )
    for listing_type, col in [
        ("Prodej", "sale_count"),
        ("Pronájem", "rental_count"),
        ("Aukce", "auction_count"),
    ]:
        per_type = (
            company_df[company_df["listing_type"] == listing_type]
            .groupby("company_name")
            .agg(**{col: ("hash_id", "count")})
            .reset_index()
        )
        result = result.merge(per_type, on="company_name", how="left")

    for col in ("sale_count", "rental_count", "auction_count"):
        result[col] = result[col].fillna(0).astype(int)

    result = result.sort_values("total_listings", ascending=False)
    result["snapshot_date"] = snapshot_date
    logger.info("Company stats: %d companies", len(result))
    return result


def transform_disposition_distribution(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """Frequency and proportion of each disposition per city district."""
    base = _district_df(df)
    disp_df = base[base["disposition"].notna()]

    counts = (
        disp_df.groupby(["city", "district", "disposition"])
        .agg(listing_count=("hash_id", "count"))
        .reset_index()
    )
    district_totals = (
        disp_df.groupby(["city", "district"])
        .agg(district_total=("hash_id", "count"))
        .reset_index()
    )
    result = counts.merge(district_totals, on=["city", "district"], how="left")
    result["proportion"] = (result["listing_count"] / result["district_total"]).round(4)
    result = result.drop(columns=["district_total"])
    result["snapshot_date"] = snapshot_date
    logger.info("Disposition distribution: %d rows", len(result))
    return result


def transform_map_data(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """GPS-enriched listing snapshot for map-based visualizations."""
    map_df = df[df["gps_lat"].notna() & df["gps_lon"].notna()].copy()

    valid_price = map_df["price"].notna() & (map_df["price"] > 0)
    valid_size = map_df["size"].notna() & (map_df["size"] > 0)
    map_df["price_per_sqm"] = None
    map_df.loc[valid_price & valid_size, "price_per_sqm"] = (
        map_df.loc[valid_price & valid_size, "price"] /
        map_df.loc[valid_price & valid_size, "size"]
    ).round(2)

    result = map_df[
        ["hash_id", "city", "district", "disposition", "size",
         "listing_type", "price", "price_per_sqm", "gps_lat", "gps_lon", "listing_url"]
    ].copy()
    result = result.rename(columns={"size": "size_m2"})
    result["size_m2"] = result["size_m2"].astype("Int64")
    result["snapshot_date"] = snapshot_date
    logger.info("Map data: %d listings with GPS coordinates", len(result))
    return result


def transform_best_deals(df: pd.DataFrame, snapshot_date: date) -> pd.DataFrame:
    """Sale listings ranked by discount relative to their district median price/m².

    deal_score > 0 means the listing is priced below the district median —
    larger score = better deal.  Ranking is within each district (rank 1 = best).
    """
    base = _district_df(df)
    sale_df = base[
        (base["listing_type"] == "Prodej") &
        base["price"].notna() & (base["price"] > 0) &
        base["size"].notna() & (base["size"] > 0)
    ].copy()

    sale_df["price_per_sqm"] = (sale_df["price"] / sale_df["size"]).round(2)

    district_medians = (
        sale_df.groupby(["city", "district"])["price_per_sqm"]
        .median()
        .reset_index()
        .rename(columns={"price_per_sqm": "district_median_price_per_sqm"})
    )
    sale_df = sale_df.merge(district_medians, on=["city", "district"], how="left")

    sale_df["deal_score"] = (
        (sale_df["district_median_price_per_sqm"] - sale_df["price_per_sqm"]) /
        sale_df["district_median_price_per_sqm"] * 100
    ).round(2)

    sale_df["rank_in_district"] = (
        sale_df.groupby(["city", "district"])["deal_score"]
        .rank(method="dense", ascending=False)
        .astype("Int64")
    )

    result = sale_df[
        ["hash_id", "city", "district", "disposition", "size",
         "price", "price_per_sqm", "district_median_price_per_sqm",
         "deal_score", "rank_in_district", "listing_url"]
    ].copy()
    result = result.rename(columns={"size": "size_m2"})
    result["size_m2"] = result["size_m2"].astype("Int64")
    result["district_median_price_per_sqm"] = result["district_median_price_per_sqm"].round(2)
    result["snapshot_date"] = snapshot_date
    result = result.sort_values("deal_score", ascending=False)
    logger.info("Best deals: %d sale listings ranked", len(result))
    return result


_DISPOSITION_SCORES = {
    "3+kk": 100, "2+kk": 90, "4+kk": 80, "3+1": 75, "2+1": 70,
    "4+1": 65, "1+kk": 60, "1+1": 55, "5+kk": 45, "5+1": 40,
    "6+": 30, "atypický": 20,
}
_DISPOSITION_DEFAULT = 50

_SCORE_WEIGHTS = {
    "price_score": 0.40,
    "nearby_score": 0.20,
    "trend_score": 0.20,
    "freshness_score": 0.15,
    "disposition_score": 0.05,
}


def transform_value_scores(df: pd.DataFrame, snapshot_date: date, conn) -> pd.DataFrame:
    """Composite 0-100 opportunity score for each active sale listing.

    Sub-scores:
      price_score (40%)  — percentile rank within district, inverted
      nearby_score (20%) — discount vs GPS-nearest 20 listings median
      trend_score (20%)  — district price trend vs previous snapshot
      freshness_score (15%) — linear decay from date_added, 0 at 90 days
      disposition_score (5%) — Czech market desirability of room config
    """
    import numpy as np

    base = _district_df(df)
    work = base[
        base["price"].notna() & (base["price"] > 0) &
        base["size"].notna() & (base["size"] > 0)
    ].copy()

    if work.empty:
        logger.info("Value scores: no eligible listings")
        return pd.DataFrame()

    work["price_per_sqm"] = work["price"] / work["size"]

    # days_on_market
    work["days_on_market"] = (
        pd.Timestamp(snapshot_date) - pd.to_datetime(work["date_added"])
    ).dt.days.clip(lower=0)

    # --- price_score ---
    work["price_rank"] = work.groupby(["city", "district"])["price_per_sqm"].rank(
        pct=True, ascending=True
    )
    work["price_score"] = ((1.0 - work["price_rank"]) * 100.0).round(2)

    # --- nearby_score (haversine KNN, numpy only) ---
    gps_mask = work["gps_lat"].notna() & work["gps_lon"].notna() & work["price_per_sqm"].notna()
    gps_df = work[gps_mask].copy()

    if len(gps_df) > 1:
        lats = np.radians(gps_df["gps_lat"].values)
        lons = np.radians(gps_df["gps_lon"].values)
        dlat = lats[:, None] - lats[None, :]
        dlon = lons[:, None] - lons[None, :]
        a = (np.sin(dlat / 2) ** 2
             + np.cos(lats[:, None]) * np.cos(lats[None, :]) * np.sin(dlon / 2) ** 2)
        dist = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))  # radians (proportional)
        k = min(20, len(gps_df) - 1)
        ppsqm = gps_df["price_per_sqm"].values
        nearby_scores = []
        for i in range(len(gps_df)):
            neighbours = np.argpartition(dist[i], k + 1)[:k + 1]
            neighbours = neighbours[neighbours != i][:k]
            med = float(np.median(ppsqm[neighbours]))
            if med > 0:
                pct_discount = (med - ppsqm[i]) / med
                score = max(0.0, min(100.0, (pct_discount + 1.0) * 50.0))
            else:
                score = 50.0
            nearby_scores.append(round(score, 2))
        gps_df = gps_df.copy()
        gps_df["nearby_score"] = nearby_scores
        work = work.merge(gps_df[["hash_id", "nearby_score"]], on="hash_id", how="left")
    else:
        work["nearby_score"] = None

    # --- trend_score (requires historical district medians) ---
    try:
        hist_df = pd.read_sql(
            """
            SELECT city, district, listing_type, median_price_per_sqm, snapshot_date
            FROM g_district_price_per_sqm
            WHERE listing_type = 'Prodej' AND snapshot_date < %s
            ORDER BY snapshot_date DESC
            LIMIT 1000
            """,
            conn,
            params=[snapshot_date],
        )
    except Exception:
        hist_df = pd.DataFrame()

    if hist_df.empty:
        work["trend_score"] = 50.0
    else:
        latest_hist = (
            hist_df.sort_values("snapshot_date", ascending=False)
            .groupby(["city", "district"])
            .first()
            .reset_index()[["city", "district", "median_price_per_sqm"]]
            .rename(columns={"median_price_per_sqm": "hist_median"})
        )
        today_med = (
            work.groupby(["city", "district"])["price_per_sqm"]
            .median()
            .reset_index()
            .rename(columns={"price_per_sqm": "today_median"})
        )
        trend_df = today_med.merge(latest_hist, on=["city", "district"], how="left")

        def _trend(row):
            if pd.isna(row["hist_median"]) or row["hist_median"] <= 0:
                return 50.0
            pct = (row["today_median"] - row["hist_median"]) / row["hist_median"]
            clamped = max(-0.20, min(0.20, pct))
            return round((clamped + 0.20) / 0.40 * 100.0, 2)

        trend_df["trend_score"] = trend_df.apply(_trend, axis=1)
        work = work.merge(
            trend_df[["city", "district", "trend_score"]], on=["city", "district"], how="left"
        )
        work["trend_score"] = work["trend_score"].fillna(50.0)

    # --- freshness_score ---
    work["freshness_score"] = (
        (1.0 - (work["days_on_market"].clip(upper=90) / 90.0)) * 100.0
    ).round(2)
    work["freshness_score"] = work["freshness_score"].fillna(50.0)

    # --- disposition_score ---
    work["disposition_score"] = (
        work["disposition"].map(_DISPOSITION_SCORES).fillna(_DISPOSITION_DEFAULT)
    )

    # --- composite value_score (renormalize if nearby_score is null) ---
    def _composite(row):
        total_w = 0.0
        total_v = 0.0
        for col, w in _SCORE_WEIGHTS.items():
            v = row[col]
            if pd.notna(v):
                total_v += v * w
                total_w += w
        if total_w == 0:
            return None
        return round(total_v / total_w, 2)

    work["value_score"] = work.apply(_composite, axis=1)

    result = work[[
        "hash_id", "city", "district", "disposition", "size",
        "price", "price_per_sqm", "listing_url", "days_on_market",
        "price_score", "nearby_score", "trend_score",
        "freshness_score", "disposition_score", "value_score",
    ]].copy()
    result = result.rename(columns={"size": "size_m2"})
    result["size_m2"] = result["size_m2"].astype("Int64")
    result["days_on_market"] = result["days_on_market"].astype("Int64")
    result["snapshot_date"] = snapshot_date
    result = result.sort_values("value_score", ascending=False, na_position="last")
    logger.info("Value scores: %d listings scored", len(result))
    return result


# --------------------------------------------------------------------------- #
# Write to gold
# --------------------------------------------------------------------------- #

def _native(v):
    """Convert pandas/numpy scalars to Python built-ins for psycopg2."""
    if v is pd.NA:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):
        return v.item()
    return v


def upsert_table(df: pd.DataFrame, table_name: str, conflict_cols: list, conn) -> None:
    """Insert rows into a gold table, updating non-key columns on conflict.

    Allows idempotent re-runs: re-running on the same day refreshes today's
    snapshot values rather than failing or creating duplicates.
    """
    if df.empty:
        logger.info("No rows to write to %s", table_name)
        return

    cols = list(df.columns)
    col_sql = ", ".join(cols)
    placeholders = ", ".join(["%s"] * len(cols))
    update_cols = [c for c in cols if c not in conflict_cols]

    if update_cols:
        update_sql = ", ".join(f"{c} = EXCLUDED.{c}" for c in update_cols)
        conflict_sql = (
            f"ON CONFLICT ({', '.join(conflict_cols)}) "
            f"DO UPDATE SET {update_sql}"
        )
    else:
        conflict_sql = f"ON CONFLICT ({', '.join(conflict_cols)}) DO NOTHING"

    sql = (
        f"INSERT INTO {table_name} ({col_sql}) "
        f"VALUES ({placeholders}) "
        f"{conflict_sql}"
    )

    records = [
        tuple(_native(v) for v in row)
        for row in df.itertuples(index=False, name=None)
    ]
    with conn.cursor() as cur:
        cur.executemany(sql, records)
    conn.commit()
    logger.info("Upserted %d rows into %s", len(df), table_name)


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    snapshot_date = date.today()

    conn = get_connection()
    try:
        create_gold_tables(conn)

        df = fetch_from_silver(conn)
        if df.empty:
            logger.info("Gold layer is up to date for %s. Nothing to process.", snapshot_date)
            return

        upsert_table(
            transform_district_sale_prices(df, snapshot_date),
            "g_district_sale_prices",
            ["city", "district", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_listing_type_proportions(df, snapshot_date),
            "g_listing_type_proportions",
            ["listing_type", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_district_stats(df, snapshot_date),
            "g_district_stats",
            ["city", "district", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_district_price_per_sqm(df, snapshot_date),
            "g_district_price_per_sqm",
            ["city", "district", "listing_type", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_company_stats(df, snapshot_date),
            "g_company_stats",
            ["company_name", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_disposition_distribution(df, snapshot_date),
            "g_disposition_distribution",
            ["city", "district", "disposition", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_map_data(df, snapshot_date),
            "g_map_data",
            ["hash_id", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_best_deals(df, snapshot_date),
            "g_best_deals",
            ["hash_id", "snapshot_date"],
            conn,
        )
        upsert_table(
            transform_value_scores(df, snapshot_date, conn),
            "g_value_scores",
            ["hash_id", "snapshot_date"],
            conn,
        )

        logger.info("Gold layer run complete. Snapshot date: %s", snapshot_date)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
