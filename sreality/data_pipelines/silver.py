"""
Bronze-to-silver transformation for sreality listings.

Reads new rows from the bronze `sreality` table, applies cleaning and
enrichment, and writes results to the `s_listings_sale` and
`s_listings_rental` silver tables.

SCD2 historization is propagated from bronze:
- New active bronze rows are transformed and inserted with start_date/end_date.
- Bronze rows expired today cause the corresponding silver rows to be closed out.

Run from project root:
    python -m sreality.silver
"""

import logging
import re
import pandas as pd
import psycopg2
from decouple import config
from sreality.cleaning.cleaning import run_dq_checks, remove_price_outliers
from sreality.helpers.helpers import get_connection, create_silver_table_sale, create_silver_table_rental, fetch_incremental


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
# Transformation
# --------------------------------------------------------------------------- #

def transform_rental(df: pd.DataFrame) -> pd.DataFrame:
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

    # SCD2 columns
    from datetime import date
    df["start_date"] = date.today()
    df["end_date"] = None

    # Select and order final silver columns
    silver_cols_rental = [
        "hash_id", "city", "district", "street", "disposition", "size",
        "listing_type", "listing_url", "price", "price_unit",
        "gps_lat", "gps_lon", "company_name", "date_added",
        "start_date", "end_date",
    ]

    # Filter to only rental listings
    df = df[df["listing_type"] == "Pronájem"]

    return df[silver_cols_rental]


def transform_sale(df: pd.DataFrame) -> pd.DataFrame:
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

    # SCD2 columns
    from datetime import date
    df["start_date"] = date.today()
    df["end_date"] = None

    # Select and order final silver columns
    silver_cols_sale = [
        "hash_id", "city", "district", "street", "disposition", "size",
        "listing_type", "listing_url", "price",
        "gps_lat", "gps_lon", "company_name", "date_added",
        "start_date", "end_date",
    ]

    # Filter to only sales listings
    df = df[df["listing_type"] == "Prodej"]

    return df[silver_cols_sale]

# --------------------------------------------------------------------------- #
# Write to silver
# --------------------------------------------------------------------------- #

def upsert_silver(table_name: str, df: pd.DataFrame, conn) -> None:
    """Insert transformed rows into appropriate silver table, skipping existing hash_ids."""
    if df.empty:
        logger.info("No new rows to write to %s", table_name)
        return

    cols = list(df.columns)
    col_sql = ", ".join(cols)
    placeholders = ", ".join(["%s"] * len(cols))

    sql = (
        f"INSERT INTO {table_name} ({col_sql}) "
        f"VALUES ({placeholders}) "
        f"ON CONFLICT (hash_id, start_date) DO NOTHING"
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
    logger.info("Upserted %d rows into %s", len(df), table_name)


def expire_silver_records(conn, expired_hash_ids: list) -> None:
    """Close out silver records for listings that are no longer active in bronze."""
    if not expired_hash_ids:
        return
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE s_listings_sale SET end_date = CURRENT_DATE "
            "WHERE hash_id = ANY(%s) AND end_date IS NULL",
            (expired_hash_ids,)
        )
        sale_expired = cur.rowcount
        cur.execute(
            "UPDATE s_listings_rental SET end_date = CURRENT_DATE "
            "WHERE hash_id = ANY(%s) AND end_date IS NULL",
            (expired_hash_ids,)
        )
        rental_expired = cur.rowcount
    conn.commit()
    logger.info("Expired %d sale and %d rental silver records", sale_expired, rental_expired)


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
        create_silver_table_rental(conn)
        create_silver_table_sale(conn)

        df = fetch_incremental(conn)
        if df.empty:
            logger.info("Silver layer is up to date. Nothing to process.")
            return

        # Split into new records (to insert) and expired records (to close out)
        df_new = df[df["action"] == "new"].drop(columns=["action"])
        expired_ids = df[df["action"] == "expire"]["hash_id"].tolist()

        if not df_new.empty:
            df_new = run_dq_checks(df_new)
            df_sale = remove_price_outliers(transform_sale(df_new))
            df_rental = remove_price_outliers(transform_rental(df_new))
            upsert_silver("s_listings_sale", df_sale, conn)
            upsert_silver("s_listings_rental", df_rental, conn)

        expire_silver_records(conn, expired_ids)

        logger.info("Silver layer run complete.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
