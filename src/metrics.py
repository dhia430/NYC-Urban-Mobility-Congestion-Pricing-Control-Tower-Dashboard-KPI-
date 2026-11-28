"""
src/metrics.py
KPI calculation helpers & What-If simulation formulas
NYC Urban Mobility & Congestion Pricing Dashboard
"""

import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT / "data" / "gold"
AUDIT_JSON = GOLD_DIR / "etl_audit.json"


def load_gold(name: str) -> pd.DataFrame:
    """Load a Gold CSV by logical name."""
    files = {
        "daily_kpis": GOLD_DIR / "gold_daily_kpis.csv",
        "hourly_heatmap": GOLD_DIR / "gold_hourly_heatmap.csv",
        "zone_performance": GOLD_DIR / "gold_zone_performance.csv",
        "top_corridors": GOLD_DIR / "gold_top_corridors.csv",
        "congestion_impact": GOLD_DIR / "gold_congestion_impact.csv",
    }
    path = files[name]
    if not path.exists():
        raise FileNotFoundError(f"Gold CSV not found: {path}. Run the ETL pipeline first.")
    df = pd.read_csv(path)
    return df


def apply_filters(df: pd.DataFrame, date_range=None, boroughs=None, payment_types=None, congestion_zone=None) -> pd.DataFrame:
    """Apply global dashboard filters to a dataframe."""
    if date_range and "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        start, end = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
        df = df[(df["date"] >= start) & (df["date"] <= end)]
    if boroughs and "pu_borough" in df.columns:
        df = df[df["pu_borough"].isin(boroughs)]
    if payment_types and "payment_label" in df.columns:
        df = df[df["payment_label"].isin(payment_types)]
    if congestion_zone == "Congestion-Charged Only" and "is_congestion_zone" in df.columns:
        df = df[df["is_congestion_zone"] == 1]
    elif congestion_zone == "Non-Congestion" and "is_congestion_zone" in df.columns:
        df = df[df["is_congestion_zone"] == 0]
    return df


def weighted_avg(df: pd.DataFrame, value_col: str, weight_col: str = "trip_count") -> float:
    """Compute weight-averaged metric, ignoring NaN values."""
    if df.empty or value_col not in df.columns or weight_col not in df.columns:
        return 0.0
    valid = df[[value_col, weight_col]].dropna()
    total_w = valid[weight_col].sum()
    if total_w <= 0:
        return 0.0
    return float((valid[value_col] * valid[weight_col]).sum() / total_w)


def compute_kpis(df: pd.DataFrame) -> dict:
    """Compute top-level KPIs from filtered daily_kpis or congestion_impact dataframe."""
    total_trips = df["trip_count"].sum() if "trip_count" in df.columns else 0
    gross_revenue = df["gross_revenue"].sum() if "gross_revenue" in df.columns else 0
    total_distance = (df["avg_distance"] * df["trip_count"]).sum() if "avg_distance" in df.columns else 0
    revenue_per_mile = gross_revenue / total_distance if total_distance > 0 else 0

    if "total_congestion_fees" in df.columns:
        total_cong_fees = df["total_congestion_fees"].sum()
    elif "total_cbd_fee" in df.columns or "total_cong_surcharge" in df.columns:
        cbd = df["total_cbd_fee"].sum() if "total_cbd_fee" in df.columns else 0
        surch = df["total_cong_surcharge"].sum() if "total_cong_surcharge" in df.columns else 0
        total_cong_fees = cbd + surch
    else:
        total_cong_fees = 0

    # Avg credit card tip (weighted)
    if "avg_tip_pct" in df.columns and "payment_label" in df.columns:
        cc_df = df[df["payment_label"] == "Credit Card"]
        avg_tip_pct = weighted_avg(cc_df, "avg_tip_pct", "trip_count")
    else:
        avg_tip_pct = 0.0

    return {
        "total_trips": int(total_trips),
        "gross_revenue": float(gross_revenue),
        "revenue_per_mile": float(revenue_per_mile),
        "avg_tip_pct": float(avg_tip_pct),
        "total_congestion_fees": float(total_cong_fees),
    }


def compute_mom_delta(df: pd.DataFrame) -> dict:
    """Compute Month-over-Month delta percentages."""
    if "date" not in df.columns:
        return {}

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.to_period("M")
    months = sorted(df["month"].unique())

    if len(months) < 2:
        return {}

    m1_df = df[df["month"] == months[-2]]
    m2_df = df[df["month"] == months[-1]]

    def pct_change(new, old):
        if old == 0:
            return 0
        return round((new - old) / old * 100, 1)

    k1 = compute_kpis(m1_df)
    k2 = compute_kpis(m2_df)

    return {
        "total_trips_delta": pct_change(k2["total_trips"], k1["total_trips"]),
        "gross_revenue_delta": pct_change(k2["gross_revenue"], k1["gross_revenue"]),
        "revenue_per_mile_delta": pct_change(k2["revenue_per_mile"], k1["revenue_per_mile"]),
        "avg_tip_pct_delta": pct_change(k2["avg_tip_pct"], k1["avg_tip_pct"]),
        "total_congestion_fees_delta": pct_change(k2["total_congestion_fees"], k1["total_congestion_fees"]),
        "month1": str(months[-2]),
        "month2": str(months[-1]),
    }


def simulate_whatif(
    baseline_kpis: dict,
    congestion_fee_adj: float = 0.0,
    demand_surge_pct: float = 0.0,
    price_elasticity: float = -0.3,
    baseline_avg_congestion_fee: float = 2.5,
    baseline_trips: int = None,
    baseline_cong_fee_revenue: float = None,
) -> dict:
    """
    What-If Simulator for policy decisions.

    Parameters
    ----------
    congestion_fee_adj : float
        Change in CBD congestion fee per trip (e.g., +1.50 means $1.50 increase)
    demand_surge_pct : float
        Projected demand change as a fraction (e.g., 0.1 = +10%)
    price_elasticity : float
        Price elasticity of demand (e.g., -0.3 means 1% fee increase → 0.3% demand drop)
    """
    baseline_trips = baseline_trips or baseline_kpis["total_trips"]
    baseline_revenue = baseline_kpis["gross_revenue"]
    baseline_cong = baseline_cong_fee_revenue or baseline_kpis["total_congestion_fees"]

    # Fee change effect on demand via elasticity
    if baseline_avg_congestion_fee > 0:
        fee_pct_change = congestion_fee_adj / baseline_avg_congestion_fee
    else:
        fee_pct_change = 0.0

    demand_from_elasticity = fee_pct_change * price_elasticity  # e.g., +0.6 * (-0.3) = -0.18 (18% drop)
    total_demand_change = demand_surge_pct + demand_from_elasticity

    sim_trips = baseline_trips * (1 + total_demand_change)
    # Revenue changes: base trips * (base revenue per trip + fee adj)
    if baseline_trips > 0:
        base_rev_per_trip = baseline_revenue / baseline_trips
        sim_revenue = sim_trips * (base_rev_per_trip + congestion_fee_adj)
        # Municipal fee revenue: congestion fee changes
        base_cong_per_trip = baseline_cong / baseline_trips
        sim_cong_revenue = sim_trips * (base_cong_per_trip + congestion_fee_adj)
    else:
        sim_revenue = 0
        sim_cong_revenue = 0

    return {
        "baseline_trips": baseline_trips,
        "simulated_trips": max(0, sim_trips),
        "trip_volume_change_pct": total_demand_change * 100,
        "baseline_revenue": baseline_revenue,
        "simulated_revenue": max(0, sim_revenue),
        "baseline_cong_fee_revenue": baseline_cong,
        "simulated_cong_fee_revenue": max(0, sim_cong_revenue),
        "net_revenue_change": sim_revenue - baseline_revenue,
        "demand_from_elasticity_pct": demand_from_elasticity * 100,
        "demand_from_surge_pct": demand_surge_pct * 100,
    }
