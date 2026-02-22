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

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Database helpers
# --------------------------------------------------------------------------- #

def get_connection():
    """Return a psycopg2 connection using project .env credentials."""
    return psycopg2.connect(
        host=config("POSTGRES_HOST", default="localhost"),
        port=config("POSTGRES_PORT", default=5432, cast=int),
        user=config("POSTGRES_USER"),
        password=config("POSTGRES_PASSWORD"),
        dbname=config("POSTGRES_DB"),
    )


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
    ]
    with conn.cursor() as cur:
        for ddl in ddl_statements:
            cur.execute(ddl)
    conn.commit()
    logger.info("Gold tables created/verified (8 tables)")


# --------------------------------------------------------------------------- #
# Fetch from silver
# --------------------------------------------------------------------------- #

def fetch_from_silver(conn) -> pd.DataFrame:
    """Read silver rows not yet reflected in today's gold snapshot.

    Mirrors silver's fetch_incremental pattern: returns an empty DataFrame
    when today's snapshot is already fully populated.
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
            s.price_unit,
            s.gps_lat,
            s.gps_lon,
            s.company_name,
            s.date_added
        FROM s_listings s
        WHERE NOT EXISTS (
            SELECT 1 FROM g_district_stats g
            WHERE g.snapshot_date = CURRENT_DATE
        )
    """
    df = pd.read_sql(query, conn)
    logger.info("Fetched %d silver rows for gold processing", len(df))
    return df


# --------------------------------------------------------------------------- #
# Data quality checks
# --------------------------------------------------------------------------- #

def run_dq_checks(df: pd.DataFrame) -> pd.DataFrame:
    """Perform silver-to-gold data quality checks.

    1. Null audit  — count and log nulls per column; records are kept.
    2. Deduplication — drop duplicate hash_ids within the batch.
    3. PK uniqueness — assert hash_id is unique after dedup.
    """
    # 1. Null audit
    null_counts = df.isnull().sum()
    null_cols = null_counts[null_counts > 0]
    if not null_cols.empty:
        logger.warning("Null value counts in silver batch:\n%s", null_cols.to_string())
    else:
        logger.info("No nulls found in silver batch")

    # 2. Deduplication
    before = len(df)
    df = df.drop_duplicates(subset=["hash_id"], keep="first")
    dupes = before - len(df)
    if dupes:
        logger.warning("Dropped %d duplicate hash_id rows within batch", dupes)

    # 3. PK uniqueness assertion
    assert df["hash_id"].is_unique, "hash_id is not unique after deduplication"

    logger.info(
        "DQ checks passed: %d rows, %d null columns flagged, %d duplicates removed",
        len(df), len(null_cols), dupes,
    )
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

        df = run_dq_checks(df)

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

        logger.info("Gold layer run complete. Snapshot date: %s", snapshot_date)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
