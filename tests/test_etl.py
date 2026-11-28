"""
tests/test_etl.py
Pytest data-quality & schema validation checks for the NYC Mobility Dashboard ETL.
"""

import os
import json
import pytest
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT / "data" / "gold"
PROCESSED_DIR = ROOT / "data" / "processed"
SILVER_CSV = PROCESSED_DIR / "nyc_yellow_2m_clean.csv"
AUDIT_JSON = GOLD_DIR / "etl_audit.json"

GOLD_FILES = {
    "daily_kpis": GOLD_DIR / "gold_daily_kpis.csv",
    "hourly_heatmap": GOLD_DIR / "gold_hourly_heatmap.csv",
    "zone_performance": GOLD_DIR / "gold_zone_performance.csv",
    "top_corridors": GOLD_DIR / "gold_top_corridors.csv",
    "congestion_impact": GOLD_DIR / "gold_congestion_impact.csv",
}


# ── Gold CSV existence and non-empty ───────────────────────────────────────────
class TestGoldFiles:
    @pytest.mark.parametrize("name,path", list(GOLD_FILES.items()))
    def test_gold_csv_exists(self, name, path):
        assert path.exists(), f"Gold CSV missing: {path}"

    @pytest.mark.parametrize("name,path", list(GOLD_FILES.items()))
    def test_gold_csv_nonempty(self, name, path):
        df = pd.read_csv(path)
        assert len(df) > 0, f"Gold CSV is empty: {path}"

    @pytest.mark.parametrize("name,path", list(GOLD_FILES.items()))
    def test_gold_csv_no_all_null_rows(self, name, path):
        df = pd.read_csv(path)
        assert not df.isnull().all(axis=1).any(), f"Gold CSV has fully-null rows: {path}"


# ── Silver CSV size constraint ─────────────────────────────────────────────────
class TestSilverCSV:
    def test_silver_csv_exists(self):
        assert SILVER_CSV.exists(), f"Silver CSV missing: {SILVER_CSV}"

    def test_silver_csv_size_under_1gb(self):
        size_mb = SILVER_CSV.stat().st_size / (1024 ** 2)
        assert size_mb < 1024, f"Silver CSV is {size_mb:.1f} MB — exceeds 1 GB limit!"

    def test_silver_csv_has_expected_columns(self):
        df = pd.read_csv(SILVER_CSV, nrows=100)
        expected_cols = [
            "pickup_date", "pickup_hour", "PULocationID", "DOLocationID",
            "pu_borough", "do_borough", "trip_distance", "fare_amount",
            "total_amount", "payment_label",
        ]
        for col in expected_cols:
            assert col in df.columns, f"Column '{col}' missing from Silver CSV"


# ── Data quality rules ─────────────────────────────────────────────────────────
class TestDataQuality:
    @pytest.fixture(scope="class")
    def silver_sample(self):
        """Load a chunk of the Silver CSV for quality checks."""
        chunks = []
        for chunk in pd.read_csv(SILVER_CSV, chunksize=100_000):
            chunks.append(chunk)
            if len(chunks) >= 3:
                break
        return pd.concat(chunks, ignore_index=True)

    def test_no_negative_fares(self, silver_sample):
        df = silver_sample
        assert (df["fare_amount"] > 0).all(), "Found negative or zero fares!"
        assert (df["total_amount"] > 0).all(), "Found negative or zero total_amount!"

    def test_no_null_boroughs(self, silver_sample):
        df = silver_sample
        null_pu = df["pu_borough"].isnull().sum()
        null_do = df["do_borough"].isnull().sum()
        assert null_pu == 0, f"Found {null_pu} null pu_borough values! (should be 'Unknown' instead of null)"
        assert null_do == 0, f"Found {null_do} null do_borough values! (should be 'Unknown' instead of null)"

    def test_tip_pct_bounds(self, silver_sample):
        df = silver_sample
        if "tip_pct" in df.columns:
            valid = df["tip_pct"].dropna()
            assert (valid >= 0).all(), "Found negative tip_pct values!"
            assert (valid <= 500).all(), "Found tip_pct > 500% — unreasonable!"

    def test_trip_duration_bounds(self, silver_sample):
        df = silver_sample
        assert (df["trip_duration_min"] >= 1).all(), "trip_duration_min below 1 minute!"
        assert (df["trip_duration_min"] <= 180).all(), "trip_duration_min exceeds 180 minutes!"

    def test_trip_distance_bounds(self, silver_sample):
        df = silver_sample
        assert (df["trip_distance"] >= 0.1).all(), "trip_distance below 0.1 miles!"
        assert (df["trip_distance"] <= 100).all(), "trip_distance exceeds 100 miles!"

    def test_speed_cap(self, silver_sample):
        df = silver_sample
        if "avg_speed_mph" in df.columns:
            assert (df["avg_speed_mph"] <= 80).all(), "avg_speed_mph exceeds 80 mph cap!"

    def test_total_amount_ceiling(self, silver_sample):
        df = silver_sample
        assert (df["total_amount"] <= 500).all(), "total_amount exceeds $500 ceiling!"


# ── Audit JSON ─────────────────────────────────────────────────────────────────
class TestAuditJSON:
    def test_audit_exists(self):
        assert AUDIT_JSON.exists(), f"ETL audit JSON missing: {AUDIT_JSON}"

    def test_audit_has_required_fields(self):
        with open(AUDIT_JSON) as f:
            audit = json.load(f)
        required = ["raw_row_count", "clean_row_count", "drop_rate_pct", "silver_csv_size_mb"]
        for field in required:
            assert field in audit, f"Audit JSON missing field: '{field}'"

    def test_audit_drop_rate_reasonable(self):
        with open(AUDIT_JSON) as f:
            audit = json.load(f)
        drop_rate = audit.get("drop_rate_pct", 0)
        assert drop_rate < 50, f"Drop rate {drop_rate:.1f}% is suspiciously high!"

    def test_audit_clean_rows_positive(self):
        with open(AUDIT_JSON) as f:
            audit = json.load(f)
        assert audit.get("clean_row_count", 0) > 0, "Clean row count is zero — ETL may have failed!"


# ── Gold daily KPIs sanity ─────────────────────────────────────────────────────
class TestGoldDailyKPIs:
    @pytest.fixture(scope="class")
    def df(self):
        return pd.read_csv(GOLD_FILES["daily_kpis"])

    def test_no_negative_revenue(self, df):
        assert (df["gross_revenue"] >= 0).all(), "Negative gross_revenue found in gold_daily_kpis!"

    def test_trip_count_positive(self, df):
        assert (df["trip_count"] > 0).all(), "Zero or negative trip_count in gold_daily_kpis!"

    def test_date_column_parseable(self, df):
        dates = pd.to_datetime(df["date"], errors="coerce")
        assert dates.notnull().all(), "Some dates in gold_daily_kpis cannot be parsed!"

    def test_borough_column_present(self, df):
        assert "pu_borough" in df.columns, "pu_borough column missing from gold_daily_kpis!"

    def test_dates_within_target_two_months(self, df):
        dates = pd.to_datetime(df["date"])
        months = dates.dt.to_period("M").nunique()
        assert months == 2, f"Expected exactly 2 target months in gold_daily_kpis, got {months}"


class TestMetricsAndSimulation:
    def test_simulate_whatif_math(self):
        import sys
        sys.path.insert(0, str(ROOT))
        from src.metrics import simulate_whatif

        baseline = {"total_trips": 1_000_000, "gross_revenue": 30_000_000.0, "total_congestion_fees": 2_000_000.0}
        res = simulate_whatif(baseline, congestion_fee_adj=1.25, demand_surge_pct=0.0, price_elasticity=-0.3, baseline_avg_congestion_fee=2.5)
        # +50% fee * -0.3 elasticity = -15% demand
        assert pytest.approx(res["trip_volume_change_pct"], rel=1e-4) == -15.0
        assert pytest.approx(res["simulated_trips"], rel=1e-4) == 850_000.0

    def test_report_assets_generated(self):
        assets_dir = ROOT / "outputs" / "report_assets"
        expected = [
            "fig1_daily_trend.png",
            "fig2_borough_revenue.png",
            "fig3_peak_heatmap.png",
            "fig4_congestion_impact.png",
            "kpi_summary.md",
        ]
        for fname in expected:
            p = assets_dir / fname
            assert p.exists(), f"Missing report asset: {p}"
            assert p.stat().st_size > 0, f"Empty report asset: {p}"
