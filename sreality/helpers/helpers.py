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
            hash_id      BIGINT,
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
            date_added   TIMESTAMP,
            start_date   DATE NOT NULL DEFAULT CURRENT_DATE,
            end_date     DATE,
            PRIMARY KEY (hash_id, start_date)
        )
    """
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
    logger.info("Silver table s_listings_sale ready")


def create_silver_table_rental(conn) -> None:
    """Create the s_listings_rental table if it does not already exist."""
    ddl = """
        CREATE TABLE IF NOT EXISTS s_listings_rental (
            hash_id      BIGINT,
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
            date_added   TIMESTAMP,
            start_date   DATE NOT NULL DEFAULT CURRENT_DATE,
            end_date     DATE,
            PRIMARY KEY (hash_id, start_date)
        )
    """
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
    logger.info("Silver table s_listings_rental ready")


def fetch_incremental(conn) -> pd.DataFrame:
    """Return bronze rows that need silver processing.

    Returns two categories of rows identified by an 'action' column:
    - 'new'    : active bronze records (end_date IS NULL) not yet in any active
                 silver row — these should be transformed and inserted.
    - 'expire' : bronze records expired today (end_date = CURRENT_DATE) that
                 still have an active silver row — these should be closed out.
    """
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
            b.seo_category_type_cb,
            'new' AS action
        FROM sreality b
        WHERE b.end_date IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM s_listings_sale s
              WHERE s.hash_id = b.hash_id AND s.end_date IS NULL
          )
          AND NOT EXISTS (
              SELECT 1 FROM s_listings_rental r
              WHERE r.hash_id = b.hash_id AND r.end_date IS NULL
          )

        UNION ALL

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
            b.seo_category_type_cb,
            'expire' AS action
        FROM sreality b
        WHERE b.end_date = CURRENT_DATE
          AND (
              EXISTS (
                  SELECT 1 FROM s_listings_sale s
                  WHERE s.hash_id = b.hash_id AND s.end_date IS NULL
              )
              OR EXISTS (
                  SELECT 1 FROM s_listings_rental r
                  WHERE r.hash_id = b.hash_id AND r.end_date IS NULL
              )
          )
    """
    df = pd.read_sql(query, conn)
    new_count = (df["action"] == "new").sum()
    expire_count = (df["action"] == "expire").sum()
    logger.info("Fetched %d new bronze rows and %d rows to expire", new_count, expire_count)
    return df
