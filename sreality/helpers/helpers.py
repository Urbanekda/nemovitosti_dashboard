import logging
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


def create_silver_table_sale(conn) -> None:
    """Create the s_listings_sale table if it does not already exist."""
    ddl = """
        CREATE TABLE IF NOT EXISTS s_listings_sale (
            hash_id      BIGINT           PRIMARY KEY,
            city         TEXT,
            district     TEXT,
            street       TEXT,
            disposition  TEXT,
            size         INTEGER,
            listing_type TEXT,
            listing_url  TEXT,
            price        NUMERIC,
            gps_lat      DOUBLE PRECISION,
            gps_lon      DOUBLE PRECISION,
            company_name TEXT,
            date_added   TIMESTAMP
        )
    """
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
    logger.info("Silver table s_listings ready")

def create_silver_table_rental(conn) -> None:
    """Create the s_listings_rental table if it does not already exist."""
    ddl = """
        CREATE TABLE IF NOT EXISTS s_listings_rental (
            hash_id      BIGINT           PRIMARY KEY,
            city         TEXT,
            district     TEXT,
            street       TEXT,
            disposition  TEXT,
            size         INTEGER,
            listing_type TEXT,
            listing_url  TEXT,
            price        NUMERIC,
            price_unit   TEXT,
            gps_lat      DOUBLE PRECISION,
            gps_lon      DOUBLE PRECISION,
            company_name TEXT,
            date_added   TIMESTAMP
        )
    """
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
    logger.info("Silver table s_listings ready")


def fetch_incremental(conn) -> pd.DataFrame:
    """Read bronze rows whose hash_id is not yet present in s_listings."""
    query = """
        SELECT
            b.hash_id,
            b.locality,
            b.name,
            b.price_czk_value_raw,
            b.price_czk_unit,
            b.gps_lat,
            b.gps_lon,
            b.company_name,
            b.scraped_at,
            b.seo_locality,
            b.seo_category_main_cb,
            b.seo_category_type_cb
        FROM sreality b
        LEFT JOIN s_listings s ON b.hash_id = s.hash_id
        WHERE s.hash_id IS NULL
    """
    df = pd.read_sql(query, conn)
    logger.info("Fetched %d new bronze rows not yet in silver", len(df))
    return df

