"""
Bronze-to-silver transformation for sreality listings.

Reads new rows from the bronze `sreality` table, applies cleaning and
enrichment, and writes results to the `s_listings` silver table.

Run from project root:
    python -m sreality.silver
"""

import logging
import re

import pandas as pd
import psycopg2
from decouple import config

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# Lookup tables for URL construction
# --------------------------------------------------------------------------- #

TYPE_SLUG = {
    1: "prodej",
    2: "pronajem",
    3: "aukce",
}

CATEGORY_SLUG = {
    1: "byt",
    2: "dum",
    3: "pozemek",
    4: "kancelar",
    5: "ostatni",
}

BASE_URL = "https://www.sreality.cz/detail"

# --------------------------------------------------------------------------- #
# Parsing helpers
# --------------------------------------------------------------------------- #

_DISPOSITION_RE = re.compile(r'\d+\+(?:kk|\d+)', re.IGNORECASE)
_SIZE_RE = re.compile(r'(\d+)[\s\xa0]*m²')
_LISTING_TYPES = ("Pronájem", "Prodej", "Aukce")

_OKRES_RE = re.compile(r'^okres\s+', re.IGNORECASE)
_PRAHA_DISTRICT_RE = re.compile(r'^Praha\s+\d+', re.IGNORECASE)


def parse_name(name: str) -> dict:
    """Extract listing_type, disposition, and size (m²) from the raw name string.

    The name column uses non-breaking spaces (\\xa0) as separators.

    Examples:
        "Pronájem bytu 1+1\\xa038\\xa0m²" -> {listing_type: "Pronájem", disposition: "1+1", size: 38}
        "Pronájem  pokoje 20\\xa0m²"       -> {listing_type: "Pronájem", disposition: None, size: 20}
        "Prodej bytu atypické 130\\xa0m²"  -> {listing_type: "Prodej",   disposition: None, size: 130}
    """
    if not name or not isinstance(name, str):
        return {"listing_type": None, "disposition": None, "size": None}

    # Normalize non-breaking spaces to regular spaces
    normalized = name.replace("\xa0", " ").strip()

    listing_type = None
    for lt in _LISTING_TYPES:
        if normalized.startswith(lt):
            listing_type = lt
            break

    match = _DISPOSITION_RE.search(normalized)
    disposition = match.group(0) if match else None

    size_match = _SIZE_RE.search(name)  # search original to handle \xa0 before m²
    size = int(size_match.group(1)) if size_match else None

    return {"listing_type": listing_type, "disposition": disposition, "size": size}


def parse_locality(locality: str) -> dict:
    """Parse the locality string into city, district, and street.

    Split on the first comma to get left_part and right_part, then apply
    pattern matching in priority order.

    Patterns handled:
        "Prostějov, okres Prostějov"                 -> city=Prostějov, district=Prostějov
        "Jesenice - Horní Jirčany, okres Praha-západ"-> city=Jesenice, district=Praha-západ
        "Lucemburská, Praha 3 - Vinohrady"           -> city=Praha, district=Praha 3, street=Lucemburská
        "Mariánskohorská, Ostrava - Moravská Ostrava"-> city=Ostrava, street=Mariánskohorská
        "Chloumecká, Mělník"                         -> city=Mělník, street=Chloumecká
        "Praha"                                      -> city=Praha
    """
    result = {"city": None, "district": None, "street": None}
    if not locality or not isinstance(locality, str):
        return result

    locality = locality.strip()

    if "," not in locality:
        result["city"] = locality
        return result

    comma_idx = locality.index(",")
    left = locality[:comma_idx].strip()
    right = locality[comma_idx + 1:].strip()

    # Pattern: right starts with "okres X"
    if _OKRES_RE.match(right):
        result["district"] = _OKRES_RE.sub("", right).strip()
        # left may be "City - Subpart" or just "City"
        result["city"] = left.split(" - ", 1)[0].strip() if " - " in left else left
        return result

    # Pattern: right is a Praha district ("Praha N" or "Praha N - Quarter")
    right_city_part = right.split(" - ", 1)[0].strip() if " - " in right else right
    if _PRAHA_DISTRICT_RE.match(right_city_part):
        result["city"] = "Praha"
        result["district"] = right_city_part  # e.g. "Praha 3"
        result["street"] = left
        return result

    # Pattern: right is "City - Quarter" or plain "City"
    if " - " in right:
        result["city"] = right.split(" - ", 1)[0].strip()
    else:
        result["city"] = right
    result["street"] = left
    return result


def build_url(row: pd.Series) -> str | None:
    """Construct the sreality.cz detail URL for a listing.

    URL format:
        https://www.sreality.cz/detail/{type}/{category}/{disposition}/{seo_locality}/{hash_id}

    If disposition is None the disposition segment is omitted (4-segment URL).
    Returns None if any required field is missing.
    """
    type_slug = TYPE_SLUG.get(row["seo_category_type_cb"])
    category_slug = CATEGORY_SLUG.get(row["seo_category_main_cb"])
    seo_locality = row["seo_locality"]
    hash_id = row["hash_id"]
    disposition = row["disposition"]

    if not all([type_slug, category_slug, seo_locality, hash_id]):
        return None

    if disposition:
        return f"{BASE_URL}/{type_slug}/{category_slug}/{disposition}/{seo_locality}/{hash_id}"
    return f"{BASE_URL}/{type_slug}/{category_slug}/{seo_locality}/{hash_id}"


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


def create_silver_table(conn) -> None:
    """Create the s_listings table if it does not already exist."""
    ddl = """
        CREATE TABLE IF NOT EXISTS s_listings (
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


# --------------------------------------------------------------------------- #
# Data quality checks
# --------------------------------------------------------------------------- #

def run_dq_checks(df: pd.DataFrame) -> pd.DataFrame:
    """Perform bronze-to-silver data quality checks.

    1. Null audit  — count and log nulls per column; records are kept.
    2. Deduplication — drop exact duplicate hash_ids within the batch.
    3. PK uniqueness — assert hash_id is unique after dedup.
    """
    # 1. Null audit
    null_counts = df.isnull().sum()
    null_cols = null_counts[null_counts > 0]
    if not null_cols.empty:
        logger.warning("Null value counts in bronze batch:\n%s", null_cols.to_string())
    else:
        logger.info("No nulls found in bronze batch")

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
# Outlier removal
# --------------------------------------------------------------------------- #

def remove_price_outliers(df: pd.DataFrame) -> pd.DataFrame:
    """Remove price outliers per listing type using the IQR method.

    For each listing_type group, rows whose price falls outside
    [Q1 - 1.5 * IQR, Q3 + 1.5 * IQR] are dropped.  Rows with a null or
    zero price are left intact — missing price is a data-quality issue
    handled elsewhere, not an outlier.

    Filtering is done per listing_type so that Pronájem (rental) and
    Prodej (sale) price distributions are evaluated independently.
    """
    valid = df["price"].notna() & (df["price"] > 0)
    before = len(df)
    drop_idx: list = []

    for lt, group in df[valid].groupby("listing_type"):
        prices = group["price"]
        q1 = prices.quantile(0.25)
        q3 = prices.quantile(0.75)
        iqr = q3 - q1
        lo = q1 - 1.5 * iqr
        hi = q3 + 1.5 * iqr
        outliers = group[~group["price"].between(lo, hi)]
        if len(outliers):
            logger.warning(
                "Price outliers [listing_type=%r]: %d rows dropped "
                "(Q1=%.0f, Q3=%.0f, IQR=%.0f, fences=[%.0f, %.0f])",
                lt, len(outliers), q1, q3, iqr, lo, hi,
            )
        drop_idx.extend(outliers.index.tolist())

    df = df.drop(index=drop_idx)
    logger.info(
        "Price outlier removal complete: %d rows dropped, %d rows retained",
        before - len(df), len(df),
    )
    return df


# --------------------------------------------------------------------------- #
# Transformation
# --------------------------------------------------------------------------- #

def transform(df: pd.DataFrame) -> pd.DataFrame:
    """Apply all silver-layer transformations and return the final DataFrame."""
    # Parse name → listing_type, disposition
    parsed_name = df["name"].apply(parse_name).apply(pd.Series)
    df["listing_type"] = parsed_name["listing_type"]
    df["disposition"] = parsed_name["disposition"]
    df["size"] = parsed_name["size"].astype("Int64")  # nullable integer

    # Parse locality → city, district, street
    parsed_loc = df["locality"].apply(parse_locality).apply(pd.Series)
    df["city"] = parsed_loc["city"]
    df["district"] = parsed_loc["district"]
    df["street"] = parsed_loc["street"]

    # Build listing URL
    df["listing_url"] = df.apply(build_url, axis=1)

    # Rename bronze columns to silver schema names
    df.rename(
        columns={
            "price_czk_value_raw": "price",
            "price_czk_unit": "price_unit",
            "scraped_at": "date_added",
        },
        inplace=True,
    )

    # Cast types
    df["hash_id"] = df["hash_id"].astype("int64")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["gps_lat"] = pd.to_numeric(df["gps_lat"], errors="coerce")
    df["gps_lon"] = pd.to_numeric(df["gps_lon"], errors="coerce")

    # Select and order final silver columns
    silver_cols = [
        "hash_id", "city", "district", "street", "disposition", "size",
        "listing_type", "listing_url", "price", "price_unit",
        "gps_lat", "gps_lon", "company_name", "date_added",
    ]
    return df[silver_cols]


# --------------------------------------------------------------------------- #
# Write to silver
# --------------------------------------------------------------------------- #

def upsert_silver(df: pd.DataFrame, conn) -> None:
    """Insert transformed rows into s_listings, skipping existing hash_ids."""
    if df.empty:
        logger.info("No new rows to write to s_listings")
        return

    cols = list(df.columns)
    col_sql = ", ".join(cols)
    placeholders = ", ".join(["%s"] * len(cols))
    sql = (
        f"INSERT INTO s_listings ({col_sql}) "
        f"VALUES ({placeholders}) "
        f"ON CONFLICT (hash_id) DO NOTHING"
    )

    def _native(v):
        """Convert pandas/numpy scalars to Python built-ins for psycopg2."""
        if v is pd.NA:
            return None
        try:
            if pd.isna(v):
                return None
        except (TypeError, ValueError):
            pass
        # numpy scalars (int64, float64, …) expose .item() → Python built-in
        if hasattr(v, "item"):
            return v.item()
        return v

    records = [
        tuple(_native(v) for v in row)
        for row in df.itertuples(index=False, name=None)
    ]

    with conn.cursor() as cur:
        cur.executemany(sql, records)
    conn.commit()
    logger.info("Upserted %d rows into s_listings", len(df))


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    conn = get_connection()
    try:
        create_silver_table(conn)

        df = fetch_incremental(conn)
        if df.empty:
            logger.info("Silver layer is up to date. Nothing to process.")
            return

        df = run_dq_checks(df)
        df = transform(df)
        df = remove_price_outliers(df)
        upsert_silver(df, conn)

        logger.info("Silver layer run complete.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
