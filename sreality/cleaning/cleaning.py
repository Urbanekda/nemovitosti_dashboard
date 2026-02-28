import logging
import pandas as pd
import psycopg2
logger = logging.getLogger(__name__)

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