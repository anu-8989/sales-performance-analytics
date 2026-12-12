"""Generate a synthetic CRM-style B2B sales dataset with realistic data quality issues.

Outputs raw CSV files under data/raw/:
- sales_reps.csv (20 reps)
- products.csv (16 products)
- customers_raw.csv (800 unique customers + injected duplicates/missing fields)
- orders_raw.csv (3,800 base orders + injected duplicates, missing values, and invalid rows)
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"

REGIONS = ["North America", "EMEA", "APAC", "LATAM"]
REGION_WEIGHTS = [0.42, 0.28, 0.18, 0.12]

SEGMENTS = ["Enterprise", "Mid-Market", "SMB"]
SEGMENT_WEIGHTS = [0.20, 0.35, 0.45]

INDUSTRIES = [
    "FinTech",
    "Healthcare",
    "Retail & E-Commerce",
    "Manufacturing",
    "Enterprise SaaS",
    "Logistics",
    "Media & Telecom",
    "Education",
]

FIRST_NAMES = [
    "Ava", "Liam", "Noah", "Maya", "Ethan", "Sophia", "Lucas", "Aria",
    "Mason", "Elena", "Oliver", "Zoe", "Elijah", "Nora", "Julian", "Chloe",
    "Caleb", "Hannah", "Leo", "Priya",
]
LAST_NAMES = [
    "Patel", "Carter", "Nguyen", "Brooks", "Kim", "Diaz", "Foster", "Bennett",
    "Sharma", "Reed", "Morales", "Hayes", "Kowalski", "Park", "Sullivan", "Rao",
    "Turner", "Alvarez", "Hughes", "Chen",
]

COMPANY_PREFIXES = [
    "Apex", "Vertex", "Nimbus", "Stratos", "Vanguard", "Pulse", "Summit", "Cobalt",
    "Horizon", "Beacon", "Crest", "Meridian", "Quantum", "Atlas", "Keystone", "Pinnacle",
    "Northstar", "Catalyst", "Bluewave", "Aether", "Bridge", "Vector", "Harbor", "Everest",
    "Solstice", "Ironclad", "Clearview", "Signal", "foundry", "Orbit", "Lumen", "Redwood",
    "Silverline", "Oakridge", "Pacific", "Alpine", "Cascade", "Canyon", "Terra", "Kinetic",
]
COMPANY_CORES = [
    "Systems", "Analytics", "Cloud", "Health", "Logistics", "Financial", "Dynamics",
    "Networks", "Solutions", "Labs", "Industries", "Retail", "Security", "Digital",
    "Ventures", "Robotics", "Bio", "Commerce", "Media", "Data",
]
COMPANY_SUFFIXES = ["Inc.", "Corp.", "LLC", "Group", "Technologies", "Partners"]


def _generate_sales_reps(rng: random.Random) -> pd.DataFrame:
    """Create 20 sales representatives distributed across all 4 regions."""
    rep_counts = {"North America": 8, "EMEA": 5, "APAC": 4, "LATAM": 3}
    rows = []
    idx = 1
    used_names: set[str] = set()
    for region, count in rep_counts.items():
        for _ in range(count):
            while True:
                name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                if name not in used_names:
                    used_names.add(name)
                    break
            hire_date = date(2020, 1, 1) + timedelta(days=rng.randint(0, 1400))
            quota_base = {"North America": 950_000, "EMEA": 750_000, "APAC": 600_000, "LATAM": 480_000}[region]
            annual_quota = round(quota_base * rng.uniform(0.85, 1.25), -3)
            rows.append(
                {
                    "rep_id": f"REP-{idx:03d}",
                    "rep_name": name,
                    "region": region,
                    "hire_date": hire_date.isoformat(),
                    "annual_quota": annual_quota,
                }
            )
            idx += 1
    return pd.DataFrame(rows)


def _generate_products() -> pd.DataFrame:
    """Create a 16-item B2B SaaS & services product catalog."""
    catalog = [
        ("PROD-001", "Core CRM Suite - Starter", "Core Platform", 3200.0),
        ("PROD-002", "Core CRM Suite - Growth", "Core Platform", 7500.0),
        ("PROD-003", "Core CRM Suite - Enterprise", "Core Platform", 18500.0),
        ("PROD-004", "Revenue Intelligence Hub", "Core Platform", 12000.0),
        ("PROD-005", "Predictive Forecasting Pack", "Analytics Add-On", 4800.0),
        ("PROD-006", "Executive BI Connector", "Analytics Add-On", 3600.0),
        ("PROD-007", "Attribution & Funnel Module", "Analytics Add-On", 5400.0),
        ("PROD-008", "AI Deal Scoring Engine", "Analytics Add-On", 6800.0),
        ("PROD-009", "CRM Data Migration Package", "Professional Services", 6500.0),
        ("PROD-010", "Custom API Integration", "Professional Services", 9200.0),
        ("PROD-011", "Sales Ops Enablement Workshop", "Professional Services", 4200.0),
        ("PROD-012", "Dedicated Implementation Sprint", "Professional Services", 14500.0),
        ("PROD-013", "Priority SLA Support", "Enterprise Support", 2800.0),
        ("PROD-014", "24/7 Technical Account Manager", "Enterprise Support", 11000.0),
        ("PROD-015", "Compliance & Audit Vault", "Enterprise Support", 5900.0),
        ("PROD-016", "Sandbox & Multi-Region Failover", "Enterprise Support", 8400.0),
    ]
    return pd.DataFrame(catalog, columns=["product_id", "product_name", "category", "unit_price"])


def _generate_customers_raw(rng: random.Random, num_customers: int = 800) -> pd.DataFrame:
    """Generate 800 unique customers plus injected duplicates and missing values."""
    used_companies: set[str] = set()
    clean_rows = []
    for i in range(1, num_customers + 1):
        while True:
            prefix = rng.choice(COMPANY_PREFIXES).capitalize()
            core = rng.choice(COMPANY_CORES)
            suffix = rng.choice(COMPANY_SUFFIXES)
            company = f"{prefix} {core} {suffix}"
            if company not in used_companies:
                used_companies.add(company)
                break

        region = rng.choices(REGIONS, weights=REGION_WEIGHTS, k=1)[0]
        segment = rng.choices(SEGMENTS, weights=SEGMENT_WEIGHTS, k=1)[0]
        industry = rng.choice(INDUSTRIES)
        signup = date(2021, 1, 1) + timedelta(days=rng.randint(0, 1460))
        slug = prefix.lower() + "." + core.lower() + f"{i}"
        email = f"billing@{slug}.com"
        clean_rows.append(
            {
                "customer_id": f"CUST-{i:04d}",
                "company_name": company,
                "region": region,
                "segment": segment,
                "industry": industry,
                "signup_date": signup.isoformat(),
                "account_email": email,
            }
        )

    df = pd.DataFrame(clean_rows)

    # Inject missing non-key fields into base rows (to be cleaned/imputed)
    missing_email_idx = rng.sample(range(num_customers), 28)
    df.loc[missing_email_idx, "account_email"] = np.nan

    missing_industry_idx = rng.sample(range(num_customers), 16)
    df.loc[missing_industry_idx, "industry"] = np.nan

    # Inject casing/whitespace noise on a subset of rows
    noisy_idx = rng.sample(range(num_customers), 45)
    for idx in noisy_idx:
        df.loc[idx, "segment"] = f"  {str(df.loc[idx, 'segment']).lower()} "
        df.loc[idx, "region"] = f" {df.loc[idx, 'region']}  "

    # Inject 36 duplicate customer records (some exact, some with missing fields)
    dup_indices = rng.sample(range(num_customers), 36)
    dups = df.iloc[dup_indices].copy()
    dups.iloc[:12, dups.columns.get_loc("region")] = np.nan
    dups.iloc[12:22, dups.columns.get_loc("account_email")] = np.nan
    dups["company_name"] = dups["company_name"].astype(str) + " "

    raw_df = pd.concat([df, dups], ignore_index=True)
    raw_df = raw_df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    return raw_df


def _win_probability(segment: str, discount_pct: float, region: str) -> float:
    """Model realistic win probability by customer segment, discount tier, and region."""
    if discount_pct == 0:
        tier = "none"
    elif discount_pct <= 10:
        tier = "low"
    elif discount_pct <= 20:
        tier = "medium"
    else:
        tier = "high"

    base_rates = {
        "Enterprise": {"none": 0.42, "low": 0.55, "medium": 0.48, "high": 0.30},
        "Mid-Market": {"none": 0.52, "low": 0.63, "medium": 0.56, "high": 0.37},
        "SMB": {"none": 0.61, "low": 0.67, "medium": 0.51, "high": 0.35},
    }
    region_adj = {"North America": 0.03, "EMEA": 0.01, "APAC": -0.01, "LATAM": -0.03}[region]
    prob = base_rates[segment][tier] + region_adj
    return max(0.15, min(0.85, prob))


def _generate_orders_raw(
    rng: random.Random,
    np_rng: np.random.Generator,
    customers_clean_ref: pd.DataFrame,
    products_df: pd.DataFrame,
    reps_df: pd.DataFrame,
    num_base_orders: int = 3800,
) -> pd.DataFrame:
    """Generate 3,800 base orders across 24 months (2024-2025) plus realistic dirty data."""
    # Map clean customer attributes (strip whitespace/lowercase used during noise injection)
    cust_lookup = customers_clean_ref.drop_duplicates(subset=["customer_id"]).copy()
    cust_lookup["region_clean"] = cust_lookup["region"].astype(str).str.strip()
    cust_lookup["segment_clean"] = (
        cust_lookup["segment"].astype(str).str.strip().str.lower().map(
            {"enterprise": "Enterprise", "mid-market": "Mid-Market", "smb": "SMB"}
        )
    )
    # Assign customer purchasing propensity so top Enterprise accounts stand out naturally
    cust_ids = cust_lookup["customer_id"].tolist()
    cust_segments = dict(zip(cust_lookup["customer_id"], cust_lookup["segment_clean"]))
    cust_regions = dict(zip(cust_lookup["customer_id"], cust_lookup["region_clean"]))

    vip_enterprise = [c for c in cust_ids if cust_segments[c] == "Enterprise"][:25]
    cust_weights = []
    for cid in cust_ids:
        if cid in vip_enterprise:
            cust_weights.append(5.5)
        elif cust_segments[cid] == "Enterprise":
            cust_weights.append(1.5)
        elif cust_segments[cid] == "Mid-Market":
            cust_weights.append(1.1)
        else:
            cust_weights.append(0.8)

    reps_by_region = {
        region: reps_df[reps_df["region"] == region]["rep_id"].tolist() for region in REGIONS
    }
    prod_records = products_df.to_dict("records")

    # Build 24 monthly buckets (2024-01 through 2025-12) with growth + Q4 seasonality
    months: list[tuple[int, int]] = []
    month_weights: list[float] = []
    for year_idx, year in enumerate([2024, 2025]):
        year_growth = 1.0 + 0.22 * year_idx
        for m in range(1, 13):
            seasonality = {
                1: 0.78, 2: 0.82, 3: 1.02, 4: 0.94, 5: 0.98, 6: 1.12,
                7: 0.92, 8: 0.95, 9: 1.08, 10: 1.05, 11: 1.18, 12: 1.32,
            }[m]
            months.append((year, m))
            month_weights.append(year_growth * seasonality)

    discount_choices = [0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0]
    discount_weights_by_seg = {
        "Enterprise": [0.18, 0.22, 0.24, 0.16, 0.10, 0.06, 0.04],
        "Mid-Market": [0.24, 0.24, 0.22, 0.14, 0.08, 0.05, 0.03],
        "SMB": [0.36, 0.24, 0.18, 0.10, 0.06, 0.04, 0.02],
    }

    rows = []
    for i in range(1, num_base_orders + 1):
        cid = rng.choices(cust_ids, weights=cust_weights, k=1)[0]
        seg = cust_segments[cid]
        region = cust_regions[cid]
        rep_id = rng.choice(reps_by_region[region])

        # Enterprise tends toward higher-priced products and multi-seat quantities
        if seg == "Enterprise":
            prod = rng.choices(
                prod_records,
                weights=[1, 2, 5, 4, 3, 2, 3, 4, 2, 3, 1, 4, 2, 4, 3, 3],
                k=1,
            )[0]
            qty = int(np_rng.integers(2, 9))
        elif seg == "Mid-Market":
            prod = rng.choices(
                prod_records,
                weights=[2, 4, 2, 3, 3, 3, 3, 2, 3, 2, 2, 2, 3, 2, 2, 1],
                k=1,
            )[0]
            qty = int(np_rng.integers(1, 5))
        else:
            prod = rng.choices(
                prod_records,
                weights=[5, 3, 1, 1, 2, 3, 2, 1, 2, 1, 3, 1, 4, 1, 1, 1],
                k=1,
            )[0]
            qty = int(np_rng.integers(1, 3))

        year, month = rng.choices(months, weights=month_weights, k=1)[0]
        day = rng.randint(1, 28)
        close_dt = date(year, month, day)
        cycle_days = rng.randint(14, 75) if seg == "Enterprise" else rng.randint(5, 40)
        order_dt = close_dt - timedelta(days=cycle_days)

        discount_pct = rng.choices(discount_choices, weights=discount_weights_by_seg[seg], k=1)[0]
        win_prob = _win_probability(seg, discount_pct, region)
        stage = "Closed Won" if rng.random() < win_prob else "Closed Lost"

        unit_price = float(prod["unit_price"])
        total_amount = round(qty * unit_price * (1.0 - discount_pct / 100.0), 2)

        rows.append(
            {
                "order_id": f"ORD-{i:05d}",
                "customer_id": cid,
                "product_id": prod["product_id"],
                "rep_id": rep_id,
                "order_date": order_dt.isoformat(),
                "close_date": close_dt.isoformat(),
                "stage": stage,
                "quantity": qty,
                "unit_price": unit_price,
                "discount_pct": discount_pct,
                "total_amount": total_amount,
            }
        )

    df = pd.DataFrame(rows)
    df["total_amount"] = df["total_amount"].astype(object)
    df["close_date"] = df["close_date"].astype(object)

    # Inject recoverable missing values
    missing_disc_idx = rng.sample(range(num_base_orders), 48)
    df.loc[missing_disc_idx, "discount_pct"] = np.nan

    missing_amt_idx = rng.sample(range(num_base_orders), 42)
    df.loc[missing_amt_idx, "total_amount"] = np.nan

    # Inject string formatting noise (currency signs, whitespace, mixed stage casing, slash dates)
    for idx in rng.sample(range(num_base_orders), 30):
        amt = df.loc[idx, "total_amount"]
        if pd.notna(amt):
            df.loc[idx, "total_amount"] = f"${float(amt):,.2f}"

    for idx in rng.sample(range(num_base_orders), 40):
        df.loc[idx, "stage"] = f" {str(df.loc[idx, 'stage']).lower()}  "

    for idx in rng.sample(range(num_base_orders), 35):
        dt_str = str(df.loc[idx, "close_date"])
        parts = dt_str.split("-")
        df.loc[idx, "close_date"] = f"{parts[1]}/{parts[2]}/{parts[0]}"

    # Inject 115 duplicate order rows (exact + whitespace-padded order_id)
    dup_idx = rng.sample(range(num_base_orders), 115)
    dups = df.iloc[dup_idx].copy()
    dups.iloc[:40, dups.columns.get_loc("order_id")] = (
        dups.iloc[:40]["order_id"].astype(str) + " "
    )

    # Inject 24 invalid rows (missing customer_id or non-positive quantity) to be dropped during cleaning
    bad_rows = df.iloc[rng.sample(range(num_base_orders), 24)].copy().reset_index(drop=True)
    for k in range(len(bad_rows)):
        bad_rows.loc[k, "order_id"] = f"ORD-BAD-{k + 1:03d}"
        if k < 10:
            bad_rows.loc[k, "customer_id"] = np.nan
        elif k < 18:
            bad_rows.loc[k, "quantity"] = 0
        else:
            bad_rows.loc[k, "quantity"] = -2

    raw_orders = pd.concat([df, dups, bad_rows], ignore_index=True)
    raw_orders = raw_orders.sample(frac=1.0, random_state=42).reset_index(drop=True)
    return raw_orders


def generate_all_raw_data(seed: int = 42) -> dict[str, int]:
    """Generate all raw CRM CSV datasets under data/raw/ and return row counts."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    reps_df = _generate_sales_reps(rng)
    products_df = _generate_products()
    customers_raw_df = _generate_customers_raw(rng, num_customers=800)

    # Pass clean customer_id + region/segment lookup without modifying customers_raw_df
    customers_ref = customers_raw_df.dropna(subset=["region", "segment"]).drop_duplicates(subset=["customer_id"])
    orders_raw_df = _generate_orders_raw(
        rng=rng,
        np_rng=np_rng,
        customers_clean_ref=customers_ref,
        products_df=products_df,
        reps_df=reps_df,
        num_base_orders=3800,
    )

    reps_df.to_csv(RAW_DIR / "sales_reps.csv", index=False)
    products_df.to_csv(RAW_DIR / "products.csv", index=False)
    customers_raw_df.to_csv(RAW_DIR / "customers_raw.csv", index=False)
    orders_raw_df.to_csv(RAW_DIR / "orders_raw.csv", index=False)

    return {
        "sales_reps": len(reps_df),
        "products": len(products_df),
        "customers_raw": len(customers_raw_df),
        "orders_raw": len(orders_raw_df),
    }


if __name__ == "__main__":
    counts = generate_all_raw_data()
    print("Generated raw datasets:", counts)
