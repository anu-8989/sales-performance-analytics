"""Clean raw CRM CSV files with Pandas and load them into a normalized SQLite database."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "cleaned"
DB_PATH = PROJECT_ROOT / "data" / "sales_analytics.db"
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
REPORT_PATH = PROJECT_ROOT / "output" / "cleaning_report.json"

REGION_MAP = {
    "north america": "North America",
    "emea": "EMEA",
    "apac": "APAC",
    "latam": "LATAM",
}

SEGMENT_MAP = {
    "enterprise": "Enterprise",
    "mid-market": "Mid-Market",
    "smb": "SMB",
}

STAGE_MAP = {
    "closed won": "Closed Won",
    "closed lost": "Closed Lost",
}


def _strip_string_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Trim leading/trailing whitespace on string columns while preserving NaNs."""
    cleaned = df.copy()
    for col in columns:
        if col in cleaned.columns:
            mask = cleaned[col].notna()
            cleaned.loc[mask, col] = cleaned.loc[mask, col].astype(str).str.strip()
            cleaned.loc[cleaned[col] == "", col] = pd.NA
    return cleaned


def clean_customers(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Deduplicate, standardize, and impute missing values in customers_raw."""
    initial_rows = len(raw_df)
    df = _strip_string_columns(
        raw_df,
        ["customer_id", "company_name", "region", "segment", "industry", "signup_date", "account_email"],
    )

    # Standardize categorical fields
    df["region"] = df["region"].str.lower().map(REGION_MAP)
    df["segment"] = df["segment"].str.lower().map(SEGMENT_MAP)

    # Drop rows missing primary key or essential dimension keys
    df = df.dropna(subset=["customer_id", "company_name"])

    # Keep the most complete row when deduplicating on customer_id
    df["_completeness"] = df.notna().sum(axis=1)
    df = df.sort_values(by=["customer_id", "_completeness"], ascending=[True, False])
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["customer_id"], keep="first").drop(columns=["_completeness"])
    duplicates_removed = before_dedup - len(df)

    # Impute missing non-critical fields
    missing_industry = int(df["industry"].isna().sum())
    missing_email = int(df["account_email"].isna().sum())
    df["industry"] = df["industry"].fillna("Unspecified")
    missing_email_mask = df["account_email"].isna()
    df.loc[missing_email_mask, "account_email"] = (
        "billing@" + df.loc[missing_email_mask, "customer_id"].str.lower() + ".example.com"
    )

    # Drop any row still missing required region or segment after deduplication
    df = df.dropna(subset=["region", "segment"])
    df["signup_date"] = pd.to_datetime(df["signup_date"]).dt.strftime("%Y-%m-%d")
    df = df.sort_values("customer_id").reset_index(drop=True)

    stats = {
        "raw_rows": initial_rows,
        "clean_rows": len(df),
        "duplicates_removed": duplicates_removed,
        "missing_industry_imputed": missing_industry,
        "missing_email_imputed": missing_email,
    }
    return df, stats


def clean_orders(
    raw_df: pd.DataFrame,
    valid_customer_ids: set[str],
    valid_product_ids: set[str],
    valid_rep_ids: set[str],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean duplicate, malformed, and missing fields in orders_raw."""
    initial_rows = len(raw_df)
    df = _strip_string_columns(
        raw_df,
        ["order_id", "customer_id", "product_id", "rep_id", "order_date", "close_date", "stage"],
    )

    # Standardize stage names
    df["stage"] = df["stage"].str.lower().map(STAGE_MAP)

    # Clean currency strings on total_amount (e.g. "$14,250.00" -> 14250.00)
    amt_mask = df["total_amount"].notna()
    df.loc[amt_mask, "total_amount"] = (
        df.loc[amt_mask, "total_amount"].astype(str).str.replace(r"[$,\s]", "", regex=True)
    )
    for num_col in ["quantity", "unit_price", "discount_pct", "total_amount"]:
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce")

    # Parse mixed date formats into ISO strings
    df["order_date"] = pd.to_datetime(df["order_date"], format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")
    df["close_date"] = pd.to_datetime(df["close_date"], format="mixed", errors="coerce").dt.strftime("%Y-%m-%d")

    # Filter invalid / unrecoverable records (missing keys, orphan IDs, non-positive quantity)
    valid_mask = (
        df["order_id"].notna()
        & df["customer_id"].isin(valid_customer_ids)
        & df["product_id"].isin(valid_product_ids)
        & df["rep_id"].isin(valid_rep_ids)
        & df["stage"].notna()
        & df["order_date"].notna()
        & df["close_date"].notna()
        & df["quantity"].notna()
        & (df["quantity"] > 0)
        & df["unit_price"].notna()
        & (df["unit_price"] > 0)
    )
    invalid_rows_dropped = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()
    df["quantity"] = df["quantity"].astype(int)

    # Deduplicate on order_id, keeping the record with fewest missing fields
    df["_completeness"] = df.notna().sum(axis=1)
    df = df.sort_values(by=["order_id", "_completeness"], ascending=[True, False])
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["order_id"], keep="first").drop(columns=["_completeness"])
    duplicates_removed = before_dedup - len(df)

    # Recover missing discount_pct from total_amount when possible, else impute 0.0
    missing_disc_mask = df["discount_pct"].isna()
    missing_discount_count = int(missing_disc_mask.sum())
    recoverable_disc = missing_disc_mask & df["total_amount"].notna()
    gross = df.loc[recoverable_disc, "quantity"] * df.loc[recoverable_disc, "unit_price"]
    inferred_disc = ((1.0 - (df.loc[recoverable_disc, "total_amount"] / gross)) * 100.0).round(2).clip(0.0, 50.0)
    df.loc[recoverable_disc, "discount_pct"] = inferred_disc
    df["discount_pct"] = df["discount_pct"].fillna(0.0).clip(0.0, 50.0)

    # Recompute missing total_amount deterministically from quantity, unit_price, and discount_pct
    missing_amt_count = int(df["total_amount"].isna().sum())
    missing_amt_mask = df["total_amount"].isna()
    df.loc[missing_amt_mask, "total_amount"] = (
        df.loc[missing_amt_mask, "quantity"]
        * df.loc[missing_amt_mask, "unit_price"]
        * (1.0 - df.loc[missing_amt_mask, "discount_pct"] / 100.0)
    ).round(2)

    df["total_amount"] = df["total_amount"].round(2)
    df = df.sort_values("order_id").reset_index(drop=True)

    stats = {
        "raw_rows": initial_rows,
        "clean_rows": len(df),
        "invalid_rows_dropped": invalid_rows_dropped,
        "duplicates_removed": duplicates_removed,
        "missing_discount_recovered_or_imputed": missing_discount_count,
        "missing_total_amount_recomputed": missing_amt_count,
    }
    return df, stats


def clean_and_load_sqlite() -> dict[str, Any]:
    """Run Pandas data cleaning on raw CSVs and load tables into SQLite."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    reps_df = pd.read_csv(RAW_DIR / "sales_reps.csv")
    products_df = pd.read_csv(RAW_DIR / "products.csv")
    customers_raw = pd.read_csv(RAW_DIR / "customers_raw.csv")
    orders_raw = pd.read_csv(RAW_DIR / "orders_raw.csv")

    customers_clean, cust_stats = clean_customers(customers_raw)
    orders_clean, order_stats = clean_orders(
        orders_raw,
        valid_customer_ids=set(customers_clean["customer_id"]),
        valid_product_ids=set(products_df["product_id"]),
        valid_rep_ids=set(reps_df["rep_id"]),
    )

    reps_df.to_csv(CLEAN_DIR / "sales_reps.csv", index=False)
    products_df.to_csv(CLEAN_DIR / "products.csv", index=False)
    customers_clean.to_csv(CLEAN_DIR / "customers.csv", index=False)
    orders_clean.to_csv(CLEAN_DIR / "orders.csv", index=False)

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    if DB_PATH.exists():
        DB_PATH.unlink()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)
        reps_df.to_sql("sales_reps", conn, if_exists="append", index=False)
        products_df.to_sql("products", conn, if_exists="append", index=False)
        customers_clean.to_sql("customers", conn, if_exists="append", index=False)
        orders_clean.to_sql("orders", conn, if_exists="append", index=False)
        conn.commit()

    report = {
        "database_path": str(DB_PATH.relative_to(PROJECT_ROOT)),
        "tables": {
            "sales_reps": len(reps_df),
            "products": len(products_df),
            "customers": cust_stats,
            "orders": order_stats,
        },
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    summary = clean_and_load_sqlite()
    print(json.dumps(summary, indent=2))
