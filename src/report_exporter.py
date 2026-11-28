"""
src/report_exporter.py
Exports 4 publication-ready static PNG figures (300 DPI) + markdown KPI summary
for the 6-page academic report.
"""

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT / "data" / "gold"
OUTPUT_DIR = ROOT / "outputs" / "report_assets"
AUDIT_JSON = GOLD_DIR / "etl_audit.json"

# Design palette matching dashboard
AMBER = "#F59E0B"
SLATE = "#1E293B"
CYAN = "#06B6D4"
ROSE = "#F43F5E"
VIOLET = "#8B5CF6"
GREEN = "#10B981"
GREY = "#64748B"

BOROUGH_COLORS = {
    "Manhattan": AMBER,
    "Queens": CYAN,
    "Brooklyn": VIOLET,
    "Bronx": GREEN,
    "Staten Island": ROSE,
    "EWR": GREY,
    "Unknown": "#94A3B8",
}


def setup_style():
    plt.rcParams.update({
        "figure.facecolor": SLATE,
        "axes.facecolor": "#0F172A",
        "axes.edgecolor": "#334155",
        "axes.labelcolor": "#CBD5E1",
        "xtick.color": "#94A3B8",
        "ytick.color": "#94A3B8",
        "text.color": "#F1F5F9",
        "grid.color": "#1E293B",
        "grid.linewidth": 0.5,
        "font.family": "DejaVu Sans",
        "font.size": 10,
    })


def fig1_daily_trend(df_daily: pd.DataFrame) -> str:
    """Figure 1: Dual-axis Daily Trend (Trip Volume bars + Revenue line)"""
    setup_style()
    df = df_daily.copy()
    df["date"] = pd.to_datetime(df["date"])
    agg = df.groupby("date").agg(trip_count=("trip_count", "sum"), gross_revenue=("gross_revenue", "sum")).reset_index()
    agg = agg.sort_values("date")

    fig, ax1 = plt.subplots(figsize=(14, 5))
    fig.patch.set_facecolor(SLATE)
    ax1.set_facecolor("#0F172A")

    ax1.bar(agg["date"], agg["trip_count"] / 1000, color=AMBER, alpha=0.75, label="Trip Volume (K)", width=0.8)
    ax1.set_ylabel("Trip Volume (thousands)", color=AMBER, fontsize=11)
    ax1.tick_params(axis="y", colors=AMBER)
    ax1.tick_params(axis="x", colors="#94A3B8", rotation=45)
    ax1.set_xlabel("Date", color="#94A3B8")
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}K"))

    ax2 = ax1.twinx()
    ax2.plot(agg["date"], agg["gross_revenue"] / 1_000_000, color=CYAN, linewidth=2.5, marker="o", markersize=3, label="Gross Revenue ($M)")
    ax2.set_ylabel("Gross Revenue ($M)", color=CYAN, fontsize=11)
    ax2.tick_params(axis="y", colors=CYAN)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:.1f}M"))

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left",
               facecolor=SLATE, edgecolor=GREY, labelcolor="#F1F5F9")

    ax1.set_title("Daily Trip Volume & Gross Revenue Trend", color="#F1F5F9", fontsize=14, fontweight="bold", pad=12)
    ax1.grid(axis="y", alpha=0.2)
    fig.tight_layout()

    out = OUTPUT_DIR / "fig1_daily_trend.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor=SLATE)
    plt.close(fig)
    return str(out)


def fig2_borough_revenue(df_daily: pd.DataFrame) -> str:
    """Figure 2: Revenue & Trip Share by Borough (horizontal bar chart)"""
    setup_style()
    d = df_daily.copy()
    d["total_distance"] = d.get("avg_distance", pd.Series(0, index=d.index)) * d["trip_count"]
    df = d.groupby("pu_borough").agg(
        trip_count=("trip_count", "sum"),
        gross_revenue=("gross_revenue", "sum"),
        total_distance=("total_distance", "sum"),
    ).reset_index()
    df["revenue_per_mile"] = df["gross_revenue"] / df["total_distance"].replace(0, np.nan)
    df = df.sort_values("gross_revenue", ascending=True).tail(8)

    colors = [BOROUGH_COLORS.get(b, AMBER) for b in df["pu_borough"]]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    fig.patch.set_facecolor(SLATE)

    for ax in (ax1, ax2):
        ax.set_facecolor("#0F172A")

    # Revenue bars
    rev_m = df["gross_revenue"] / 1_000_000
    bars = ax1.barh(df["pu_borough"], rev_m, color=colors, edgecolor="none", height=0.6)
    max_x = max(rev_m.max(), 1.0)
    ax1.set_xlim(0, max_x * 1.42)
    ax1.set_xlabel("Gross Revenue ($M)", color="#94A3B8")
    ax1.set_title("Gross Revenue by Borough (with $/mi)", color="#F1F5F9", fontweight="bold")
    ax1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:.0f}M"))
    ax1.tick_params(colors="#94A3B8")
    for bar, v, rpm in zip(bars, df["gross_revenue"], df["revenue_per_mile"]):
        rpm_str = f" (${rpm:.2f}/mi)" if pd.notna(rpm) else ""
        ax1.text(bar.get_width() + max_x * 0.015, bar.get_y() + bar.get_height() / 2,
                 f"${v/1e6:.1f}M{rpm_str}", va="center", color="#F1F5F9", fontsize=8.5, parse_math=False)

    # Trip share donut (legend avoids overlapping labels for small slices)
    trip_top = df.sort_values("trip_count", ascending=False).copy()
    total_trips = trip_top["trip_count"].sum()
    major = trip_top[trip_top["trip_count"] / total_trips >= 0.01].copy()
    minor_sum = trip_top[trip_top["trip_count"] / total_trips < 0.01]["trip_count"].sum()
    if minor_sum > 0:
        major = pd.concat([major, pd.DataFrame([{"pu_borough": "Other (<1%)", "trip_count": minor_sum}])], ignore_index=True)
    wedge_colors = [BOROUGH_COLORS.get(b, GREY) for b in major["pu_borough"]]
    wedges, _ = ax2.pie(
        major["trip_count"], colors=wedge_colors, startangle=90,
        wedgeprops={"edgecolor": SLATE, "linewidth": 1.5, "width": 0.55},
    )
    legend_labels = [f"{b}: {c / total_trips * 100:.1f}%" for b, c in zip(major["pu_borough"], major["trip_count"])]
    ax2.legend(wedges, legend_labels, loc="center left", bbox_to_anchor=(0.92, 0.5),
               frameon=True, facecolor=SLATE, edgecolor=GREY, labelcolor="#F1F5F9", fontsize=9)
    ax2.set_title("Trip Share by Borough", color="#F1F5F9", fontweight="bold")

    fig.suptitle("Revenue & Trip Distribution by NYC Borough", color="#F1F5F9", fontsize=14, fontweight="bold")
    fig.tight_layout()

    out = OUTPUT_DIR / "fig2_borough_revenue.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor=SLATE)
    plt.close(fig)
    return str(out)


def fig3_heatmap(df_heatmap: pd.DataFrame) -> str:
    """Figure 3: 7×24 Heatmap – Trip Volume by Day of Week vs. Pickup Hour"""
    setup_style()

    agg = df_heatmap.groupby(["day_of_week", "pickup_hour"])["trip_count"].sum().reset_index()
    pivot = agg.pivot(index="day_of_week", columns="pickup_hour", values="trip_count").fillna(0)

    days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    pivot.index = [days[i] if i < len(days) else str(i) for i in pivot.index]

    fig, ax = plt.subplots(figsize=(16, 5))
    fig.patch.set_facecolor(SLATE)
    ax.set_facecolor("#0F172A")

    im = ax.imshow(pivot.values, cmap="YlOrRd", aspect="auto", interpolation="nearest")
    cbar = fig.colorbar(im, ax=ax, shrink=0.8)
    cbar.ax.yaxis.set_tick_params(color="#94A3B8")
    cbar.ax.set_ylabel("Trip Count", color="#94A3B8")

    ax.set_xticks(range(24))
    ax.set_xticklabels([f"{h:02d}:00" for h in range(24)], rotation=45, fontsize=8, color="#94A3B8")
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(pivot.index, color="#94A3B8")
    ax.set_xlabel("Pickup Hour", color="#94A3B8")
    ax.set_ylabel("Day of Week", color="#94A3B8")
    ax.set_title("Peak Demand Heatmap: Trip Volume by Day & Hour (All Boroughs)", color="#F1F5F9", fontsize=13, fontweight="bold")
    fig.tight_layout()

    out = OUTPUT_DIR / "fig3_peak_heatmap.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor=SLATE)
    plt.close(fig)
    return str(out)


def fig4_congestion(df_cong: pd.DataFrame) -> str:
    """Figure 4: Hourly Congestion Fee Collection & Average Speed Comparison"""
    setup_style()

    df = df_cong.copy()
    df["weighted_speed"] = df["avg_speed_mph"] * df["trip_count"]
    agg = df.groupby(["pickup_hour", "is_congestion_zone"]).agg(
        weighted_speed=("weighted_speed", "sum"),
        trip_count=("trip_count", "sum"),
        total_fee=("total_cbd_fee", "sum"),
    ).reset_index()
    agg["avg_speed"] = agg["weighted_speed"] / agg["trip_count"].replace(0, np.nan)

    cong = agg[agg["is_congestion_zone"] == 1].sort_values("pickup_hour")
    non_cong = agg[agg["is_congestion_zone"] == 0].sort_values("pickup_hour")

    hours = list(range(24))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
    fig.patch.set_facecolor(SLATE)

    # Speed comparison
    for ax in (ax1, ax2):
        ax.set_facecolor("#0F172A")

    if not cong.empty:
        ax1.plot(cong["pickup_hour"], cong["avg_speed"], color=ROSE, linewidth=2.5, marker="o", markersize=4, label="Congestion Zone")
    if not non_cong.empty:
        ax1.plot(non_cong["pickup_hour"], non_cong["avg_speed"], color=GREEN, linewidth=2.5, marker="s", markersize=4, label="Non-Congestion Zone")
    ax1.set_ylabel("Avg Speed (mph)", color="#94A3B8")
    ax1.set_title("Avg Speed: Congestion vs. Non-Congestion Zones", color="#F1F5F9", fontweight="bold")
    ax1.legend(facecolor=SLATE, edgecolor=GREY, labelcolor="#F1F5F9")
    ax1.grid(axis="y", alpha=0.2)

    # Fee collection
    if not cong.empty:
        ax2.bar(cong["pickup_hour"], cong["total_fee"] / 1000, color=AMBER, alpha=0.85, label="CBD Congestion Fee ($K)")
    ax2.set_xlabel("Hour of Day", color="#94A3B8")
    ax2.set_ylabel("CBD Fee Collected ($K)", color=AMBER)
    ax2.set_title("Hourly CBD Congestion Fee Collection", color="#F1F5F9", fontweight="bold")
    ax2.set_xticks(hours)
    ax2.set_xticklabels([f"{h}h" for h in hours], color="#94A3B8", fontsize=8)
    ax2.legend(facecolor=SLATE, edgecolor=GREY, labelcolor="#F1F5F9")
    ax2.grid(axis="y", alpha=0.2)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:.0f}K"))

    fig.suptitle("Congestion Pricing Impact: Speed vs. Fee Collection", color="#F1F5F9", fontsize=14, fontweight="bold")
    fig.tight_layout()

    out = OUTPUT_DIR / "fig4_congestion_impact.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor=SLATE)
    plt.close(fig)
    return str(out)


def generate_kpi_markdown(df_daily: pd.DataFrame, audit: dict) -> str:
    """Generate a markdown summary table of exact KPIs."""
    total_trips = df_daily["trip_count"].sum()
    gross_revenue = df_daily["gross_revenue"].sum()
    total_distance = (df_daily.get("avg_distance", pd.Series([0])) * df_daily["trip_count"]).sum()
    rev_per_mile = gross_revenue / total_distance if total_distance > 0 else 0

    cc_df = df_daily[df_daily["payment_label"] == "Credit Card"] if "payment_label" in df_daily.columns else pd.DataFrame()
    if not cc_df.empty and cc_df["trip_count"].sum() > 0:
        avg_tip = (cc_df["avg_tip_pct"].fillna(0) * cc_df["trip_count"]).sum() / cc_df["trip_count"].sum()
    else:
        avg_tip = 0

    total_cong = df_daily["total_congestion_fees"].sum() if "total_congestion_fees" in df_daily.columns else 0
    total_fare = df_daily["total_fare"].sum() if "total_fare" in df_daily.columns else 0
    total_tips = df_daily["total_tips"].sum() if "total_tips" in df_daily.columns else 0
    total_tolls = df_daily["total_tolls"].sum() if "total_tolls" in df_daily.columns else 0
    total_airport = df_daily["total_airport_fees"].sum() if "total_airport_fees" in df_daily.columns else 0

    md = f"""# NYC Urban Mobility Dashboard — KPI Summary

## Data Quality Audit
| Metric | Value |
|--------|-------|
| Raw Rows Loaded | {audit.get('raw_row_count', 'N/A'):,} |
| Clean Rows (Silver) | {audit.get('clean_row_count', 'N/A'):,} |
| Total Dropped | {audit.get('total_dropped', 'N/A'):,} |
| Drop Rate | {audit.get('drop_rate_pct', 'N/A'):.2f}% |
| Silver CSV Size | {audit.get('silver_csv_size_mb', 'N/A'):.1f} MB |
| Date Range | {audit.get('data_date_range', {}).get('min', 'N/A')} → {audit.get('data_date_range', {}).get('max', 'N/A')} |
| ETL Runtime | {audit.get('etl_runtime_seconds', 'N/A'):.1f}s |

## Executive KPIs (Full Period)
| KPI | Value |
|-----|-------|
| Total Valid Trips | {total_trips:,.0f} |
| Gross Revenue | ${gross_revenue:,.0f} |
| Revenue per Mile | ${rev_per_mile:.2f}/mi |
| Avg Credit Card Tip | {avg_tip:.1f}% |
| Total Congestion Fees | ${total_cong:,.0f} |
| Total Base Fares | ${total_fare:,.0f} |
| Total Tips | ${total_tips:,.0f} |
| Total Tolls | ${total_tolls:,.0f} |
| Total Airport Fees | ${total_airport:,.0f} |

*Generated by NYC Urban Mobility Dashboard — Antigravity*
"""
    out = OUTPUT_DIR / "kpi_summary.md"
    with open(out, "w", encoding="utf-8") as f:
        f.write(md)
    return str(out)


def run_export():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading Gold CSVs...")
    df_daily = pd.read_csv(GOLD_DIR / "gold_daily_kpis.csv")
    df_heatmap = pd.read_csv(GOLD_DIR / "gold_hourly_heatmap.csv")
    df_cong = pd.read_csv(GOLD_DIR / "gold_congestion_impact.csv")

    audit = {}
    if AUDIT_JSON.exists():
        with open(AUDIT_JSON) as f:
            audit = json.load(f)

    print("Generating Figure 1: Daily Trend...")
    p1 = fig1_daily_trend(df_daily)
    print(f"  → {p1}")

    print("Generating Figure 2: Borough Revenue...")
    p2 = fig2_borough_revenue(df_daily)
    print(f"  → {p2}")

    print("Generating Figure 3: Peak Hour Heatmap...")
    p3 = fig3_heatmap(df_heatmap)
    print(f"  → {p3}")

    print("Generating Figure 4: Congestion Impact...")
    p4 = fig4_congestion(df_cong)
    print(f"  → {p4}")

    print("Generating KPI Markdown Summary...")
    pk = generate_kpi_markdown(df_daily, audit)
    print(f"  → {pk}")

    print("\nAll report assets exported successfully.")
    return [p1, p2, p3, p4, pk]


if __name__ == "__main__":
    run_export()
