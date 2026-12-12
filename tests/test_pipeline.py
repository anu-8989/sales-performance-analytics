"""Automated verification tests for the Sales Performance Analytics pipeline."""

from __future__ import annotations

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path

from src.clean_and_load import DB_PATH, clean_and_load_sqlite
from src.generate_data import generate_all_raw_data
from src.run_analytics import run_all_analytics
from src.visualize import CHARTS_DIR, generate_all_charts


class SalesAnalyticsPipelineTest(unittest.TestCase):
    """Verify data generation, Pandas cleaning, SQLite schema, SQL queries, and charts."""

    @classmethod
    def setUpClass(cls) -> None:
        generate_all_raw_data(seed=42)
        cls.load_report = clean_and_load_sqlite()
        cls.results = run_all_analytics()
        cls.charts = generate_all_charts(cls.results)

    def test_cleaned_volume_and_integrity(self) -> None:
        cust_stats = self.load_report["tables"]["customers"]
        order_stats = self.load_report["tables"]["orders"]

        self.assertEqual(cust_stats["clean_rows"], 800)
        self.assertGreater(cust_stats["duplicates_removed"], 0)
        self.assertGreater(order_stats["clean_rows"], 3500)
        self.assertGreater(order_stats["duplicates_removed"], 0)
        self.assertGreater(order_stats["invalid_rows_dropped"], 0)

        with closing(sqlite3.connect(DB_PATH)) as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
            self.assertEqual(fk_violations, [])

            null_orders = conn.execute(
                """
                SELECT COUNT(*) FROM orders
                WHERE order_id IS NULL OR customer_id IS NULL OR product_id IS NULL
                   OR rep_id IS NULL OR discount_pct IS NULL OR total_amount IS NULL
                """
            ).fetchone()[0]
            self.assertEqual(null_orders, 0)

    def test_sql_analytics_outputs(self) -> None:
        reg = self.results["revenue_by_region"]
        self.assertEqual(len(reg), 4)
        self.assertAlmostEqual(float(reg["revenue_share_pct"].sum()), 100.0, delta=0.1)

        mom = self.results["mom_revenue_growth"]
        self.assertEqual(len(mom), 24)
        self.assertTrue(mom["mom_growth_pct"].iloc[1:].notna().all())

        seg_disc = self.results["win_rate_segment_discount"]
        self.assertEqual(len(seg_disc), 12)
        self.assertTrue(((seg_disc["win_rate_pct"] >= 0) & (seg_disc["win_rate_pct"] <= 100)).all())

        top_cust = self.results["top_customers"]
        self.assertEqual(len(top_cust), 25)
        self.assertTrue(top_cust["total_won_revenue"].is_monotonic_decreasing)

    def test_charts_generated(self) -> None:
        self.assertEqual(len(self.charts), 4)
        for chart_path in self.charts:
            self.assertTrue(Path(chart_path).exists())
            self.assertGreater(Path(chart_path).stat().st_size, 10_000)
        self.assertTrue((CHARTS_DIR / "01_revenue_by_region.png").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
