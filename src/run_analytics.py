"""Execute multi-table SQL analytics queries against SQLite and export CSV summaries."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "sales_analytics.db"
QUERIES_PATH = PROJECT_ROOT / "sql" / "analytics_queries.sql"
TABLES_DIR = PROJECT_ROOT / "output" / "tables"


def load_named_queries(sql_path: Path = QUERIES_PATH) -> dict[str, str]:
    """Parse named SQL query blocks delimited by '-- @name: <query_name>'."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*@name:\s*([a-zA-Z0-9_]+)\s*\n")
    matches = list(pattern.finditer(text))
    if not matches:
        raise ValueError(f"No named queries found in {sql_path}")

    queries: dict[str, str] = {}
    for idx, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        sql = text[start:end].strip()
        if sql:
            queries[name] = sql
    return queries


def run_all_analytics(db_path: Path = DB_PATH) -> dict[str, pd.DataFrame]:
    """Run all analytical SQL queries, save CSV outputs, and return DataFrames."""
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found at {db_path}. Run clean_and_load first.")

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    queries = load_named_queries()
    results: dict[str, pd.DataFrame] = {}

    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        for name, sql in queries.items():
            df = pd.read_sql_query(sql, conn)
            df.to_csv(TABLES_DIR / f"{name}.csv", index=False)
            results[name] = df

    return results


def print_executive_summary(results: dict[str, pd.DataFrame]) -> None:
    """Print key metrics from the SQL query outputs."""
    reg = results["revenue_by_region"]
    mom = results["mom_revenue_growth"]
    seg = results["win_rate_segment_discount"]
    top = results["top_customers"]

    total_rev = reg["total_revenue"].sum()
    total_won = int(reg["won_deals"].sum())
    total_deals = int(reg["total_deals"].sum())
    print(f"\n=== Executive Summary ===")
    print(f"Total Won Revenue: ${total_rev:,.2f} across {total_won:,} won orders ({total_deals:,} total deals)")
    print("\n--- Revenue by Region ---")
    print(reg[["revenue_rank", "region", "won_deals", "win_rate_pct", "total_revenue", "revenue_share_pct"]].to_string(index=False))
    print("\n--- Latest 6 Months Revenue & MoM Growth ---")
    print(mom.tail(6)[["sales_month", "won_orders", "monthly_revenue", "mom_growth_pct", "rolling_3m_avg_revenue"]].to_string(index=False))
    print("\n--- Win Rate by Segment & Discount Level ---")
    print(seg[["segment", "discount_level", "total_deals", "win_rate_pct", "won_revenue"]].to_string(index=False))
    print("\n--- Top 10 Customers ---")
    print(top.head(10)[["overall_rank", "company_name", "region", "segment", "won_orders", "total_won_revenue"]].to_string(index=False))


if __name__ == "__main__":
    analytics_results = run_all_analytics()
    print_executive_summary(analytics_results)
