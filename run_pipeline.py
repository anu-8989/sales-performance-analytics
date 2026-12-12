"""End-to-end runner for the Sales Performance Analytics pipeline."""

from __future__ import annotations

from src.clean_and_load import clean_and_load_sqlite
from src.generate_data import generate_all_raw_data
from src.run_analytics import print_executive_summary, run_all_analytics
from src.visualize import generate_all_charts


def main() -> None:
    print("1/4 Generating synthetic CRM datasets...")
    raw_counts = generate_all_raw_data(seed=42)
    print(f"    Raw records created: {raw_counts}")

    print("2/4 Cleaning records with Pandas and loading SQLite schema...")
    load_report = clean_and_load_sqlite()
    cust_report = load_report["tables"]["customers"]
    ord_report = load_report["tables"]["orders"]
    print(
        f"    Customers: {cust_report['raw_rows']} raw -> {cust_report['clean_rows']} clean "
        f"({cust_report['duplicates_removed']} duplicates removed)"
    )
    print(
        f"    Orders:    {ord_report['raw_rows']} raw -> {ord_report['clean_rows']} clean "
        f"({ord_report['duplicates_removed']} duplicates removed, "
        f"{ord_report['invalid_rows_dropped']} invalid dropped)"
    )

    print("3/4 Executing multi-table SQL analytics queries...")
    results = run_all_analytics()
    print_executive_summary(results)

    print("\n4/4 Rendering Matplotlib charts...")
    chart_paths = generate_all_charts(results)
    for path in chart_paths:
        print(f"    Saved {path.name}")

    print("\nPipeline completed successfully.")


if __name__ == "__main__":
    main()
