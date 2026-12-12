"""Generate publication-quality Matplotlib charts from SQL analytics outputs."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES_DIR = PROJECT_ROOT / "output" / "tables"
CHARTS_DIR = PROJECT_ROOT / "output" / "charts"

PALETTE = {
    "navy": "#1B365D",
    "blue": "#2B6CB0",
    "sky": "#63B3ED",
    "teal": "#2C7A7B",
    "green": "#2F855A",
    "coral": "#C53030",
    "amber": "#D69E2E",
    "slate": "#4A5568",
    "light_gray": "#E2E8F0",
}

SEGMENT_COLORS = {
    "Enterprise": "#1B365D",
    "Mid-Market": "#2B6CB0",
    "SMB": "#48BB78",
}

REGION_COLORS = {
    "North America": "#1B365D",
    "EMEA": "#2B6CB0",
    "APAC": "#2C7A7B",
    "LATAM": "#63B3ED",
}

DISCOUNT_ORDER = [
    "No Discount (0%)",
    "Low (1-10%)",
    "Medium (11-20%)",
    "High (21%+)",
]


def _apply_base_style() -> None:
    """Configure clean matplotlib defaults for consistent charts."""
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Arial", "Segoe UI"],
            "axes.edgecolor": "#CBD5E0",
            "axes.linewidth": 0.8,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )


def _format_currency_compact(val: float, _pos: int | None = None) -> str:
    if abs(val) >= 1_000_000:
        return f"${val / 1_000_000:.1f}M"
    if abs(val) >= 1_000:
        return f"${val / 1_000:.0f}K"
    return f"${val:,.0f}"


def _clean_axes(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def plot_revenue_by_region(df: pd.DataFrame, out_path: Path) -> Path:
    """Create horizontal bar chart of won revenue, share %, and win rate by region."""
    plot_df = df.sort_values("total_revenue", ascending=True).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    colors = [PALETTE["sky"], PALETTE["teal"], PALETTE["blue"], PALETTE["navy"]][-len(plot_df) :]

    bars = ax.barh(plot_df["region"], plot_df["total_revenue"], color=colors, height=0.58)
    _clean_axes(ax)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(_format_currency_compact))
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)

    max_rev = float(plot_df["total_revenue"].max())
    ax.set_xlim(0, max_rev * 1.32)

    for bar, (_, row) in zip(bars, plot_df.iterrows()):
        rev = float(row["total_revenue"])
        label = (
            f"${rev / 1_000_000:.2f}M  ({row['revenue_share_pct']:.1f}% share | "
            f"{row['win_rate_pct']:.1f}% win rate)"
        )
        ax.text(
            bar.get_width() + max_rev * 0.02,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center",
            ha="left",
            fontsize=9,
            color="#2D3748",
            fontweight="bold",
        )

    ax.set_title("Closed-Won Revenue & Win Rate by Region", loc="left", pad=14)
    ax.set_xlabel("Total Closed-Won Revenue (USD)")
    fig.text(0.01, -0.02, "Source: Synthetic CRM SQLite Pipeline (Closed Won Orders)", fontsize=8, color="#718096")
    plt.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_mom_revenue_growth(df: pd.DataFrame, out_path: Path) -> Path:
    """Create 2-panel chart: monthly revenue + 3M rolling avg, and MoM % growth."""
    plot_df = df.sort_values("sales_month").reset_index(drop=True)
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(11.5, 6.8), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.2]}
    )

    x = range(len(plot_df))
    ax1.bar(x, plot_df["monthly_revenue"], color=PALETTE["blue"], alpha=0.82, width=0.65, label="Monthly Revenue")
    ax1.plot(
        x,
        plot_df["rolling_3m_avg_revenue"],
        color=PALETTE["amber"],
        linewidth=2.4,
        marker="o",
        markersize=4,
        label="3-Month Rolling Avg",
    )
    _clean_axes(ax1)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(_format_currency_compact))
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.set_axisbelow(True)
    ax1.set_ylabel("Closed-Won Revenue")
    ax1.set_title("Monthly Closed-Won Revenue & Month-over-Month Growth", loc="left", pad=12)
    ax1.legend(frameon=False, loc="upper left")

    growth = plot_df["mom_growth_pct"].fillna(0.0)
    growth_colors = [PALETTE["green"] if g >= 0 else PALETTE["coral"] for g in growth]
    ax2.bar(x, growth, color=growth_colors, width=0.62, alpha=0.88)
    ax2.axhline(0, color="#4A5568", linewidth=0.9)
    _clean_axes(ax2)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.set_axisbelow(True)
    ax2.set_ylabel("MoM Growth (%)")
    ax2.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))

    tick_labels = plot_df["sales_month"].tolist()
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(tick_labels, rotation=45, ha="right", fontsize=8.5)

    plt.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_win_rate_segment_discount(df: pd.DataFrame, out_path: Path) -> Path:
    """Create grouped bar chart of win rate (%) by segment and discount tier."""
    pivot = (
        df.pivot(index="discount_level", columns="segment", values="win_rate_pct")
        .reindex(DISCOUNT_ORDER)
    )
    segments = [s for s in ["Enterprise", "Mid-Market", "SMB"] if s in pivot.columns]

    fig, ax = plt.subplots(figsize=(10.2, 5.4))
    n_groups = len(pivot.index)
    n_bars = len(segments)
    bar_width = 0.24
    positions = list(range(n_groups))

    for idx, seg in enumerate(segments):
        offset = (idx - (n_bars - 1) / 2) * bar_width
        xs = [p + offset for p in positions]
        vals = pivot[seg].values
        bars = ax.bar(xs, vals, width=bar_width, label=seg, color=SEGMENT_COLORS.get(seg, PALETTE["blue"]))
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 1.0,
                f"{val:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8.2,
                color="#2D3748",
                fontweight="bold",
            )

    _clean_axes(ax)
    ax.set_xticks(positions)
    ax.set_xticklabels(pivot.index, fontsize=9.5)
    ax.set_ylim(0, max(82.0, float(pivot.max().max()) + 12.0))
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)
    ax.set_ylabel("Win Rate (%)")
    ax.set_xlabel("Discount Level")
    ax.set_title("Deal Win Rate by Customer Segment & Discount Tier", loc="left", pad=14)
    ax.legend(title="Customer Segment", frameon=False, ncol=3, loc="upper right")

    plt.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_top_customers(df: pd.DataFrame, out_path: Path, top_n: int = 15) -> Path:
    """Create horizontal bar chart of top N customers by lifetime won revenue."""
    plot_df = df.head(top_n).sort_values("total_won_revenue", ascending=True).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10.5, 6.4))

    colors = [REGION_COLORS.get(reg, PALETTE["blue"]) for reg in plot_df["region"]]
    bars = ax.barh(plot_df["company_name"], plot_df["total_won_revenue"], color=colors, height=0.65)
    _clean_axes(ax)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(_format_currency_compact))
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)

    max_val = float(plot_df["total_won_revenue"].max())
    ax.set_xlim(0, max_val * 1.32)

    for bar, (_, row) in zip(bars, plot_df.iterrows()):
        rev = float(row["total_won_revenue"])
        label = f"${rev:,.0f} ({int(row['won_orders'])} orders | {row['segment']})"
        ax.text(
            bar.get_width() + max_val * 0.015,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center",
            ha="left",
            fontsize=8.3,
            color="#2D3748",
        )

    present_regions = [r for r in ["North America", "EMEA", "APAC", "LATAM"] if r in plot_df["region"].unique()]
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=REGION_COLORS[r], label=r) for r in present_regions
    ]
    if handles:
        ax.legend(handles=handles, title="Region", frameon=False, loc="lower right")

    ax.set_title(f"Top {len(plot_df)} Customers by Lifetime Won Revenue", loc="left", pad=14)
    ax.set_xlabel("Lifetime Closed-Won Revenue (USD)")

    plt.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out_path


def generate_all_charts(results: dict[str, pd.DataFrame] | None = None) -> list[Path]:
    """Render all 4 analytics charts to output/charts/ and return their file paths."""
    _apply_base_style()
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)

    if results is None:
        results = {
            "revenue_by_region": pd.read_csv(TABLES_DIR / "revenue_by_region.csv"),
            "mom_revenue_growth": pd.read_csv(TABLES_DIR / "mom_revenue_growth.csv"),
            "win_rate_segment_discount": pd.read_csv(TABLES_DIR / "win_rate_segment_discount.csv"),
            "top_customers": pd.read_csv(TABLES_DIR / "top_customers.csv"),
        }

    created = [
        plot_revenue_by_region(results["revenue_by_region"], CHARTS_DIR / "01_revenue_by_region.png"),
        plot_mom_revenue_growth(results["mom_revenue_growth"], CHARTS_DIR / "02_mom_revenue_growth.png"),
        plot_win_rate_segment_discount(
            results["win_rate_segment_discount"], CHARTS_DIR / "03_win_rate_segment_discount.png"
        ),
        plot_top_customers(results["top_customers"], CHARTS_DIR / "04_top_customers.png"),
    ]
    return created


if __name__ == "__main__":
    paths = generate_all_charts()
    for p in paths:
        print("Generated chart:", p)
