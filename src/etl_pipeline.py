"""
src/etl_pipeline.py
DuckDB Medallion ETL: Bronze → Silver CSV → Gold CSVs + QA audit
NYC Urban Mobility & Congestion Pricing Dashboard
"""

import os
import json
import time
import glob
import logging
from pathlib import Path

import duckdb

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Path helpers ───────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
GOLD_DIR = ROOT / "data" / "gold"

SILVER_CSV = PROCESSED_DIR / "nyc_yellow_2m_clean.csv"
AUDIT_JSON = GOLD_DIR / "etl_audit.json"

GOLD_FILES = {
    "daily_kpis": GOLD_DIR / "gold_daily_kpis.csv",
    "hourly_heatmap": GOLD_DIR / "gold_hourly_heatmap.csv",
    "zone_performance": GOLD_DIR / "gold_zone_performance.csv",
    "top_corridors": GOLD_DIR / "gold_top_corridors.csv",
    "congestion_impact": GOLD_DIR / "gold_congestion_impact.csv",
}


def _ensure_dirs():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    GOLD_DIR.mkdir(parents=True, exist_ok=True)


def run_etl():
    t0 = time.time()
    _ensure_dirs()

    # ── 1. Discover parquet files ───────────────────────────────────────────────
    parquet_files = sorted(glob.glob(str(RAW_DIR / "yellow_tripdata_*.parquet")))
    zone_csv = str(RAW_DIR / "taxi_zone_lookup.csv")

    if not parquet_files:
        raise FileNotFoundError(f"No parquet files found in {RAW_DIR}")
    if not os.path.exists(zone_csv):
        raise FileNotFoundError(f"taxi_zone_lookup.csv not found in {RAW_DIR}")

    log.info(f"Found {len(parquet_files)} parquet file(s): {[Path(p).name for p in parquet_files]}")

    con = duckdb.connect()

    # ── 2. Bronze layer: load & union all parquet files ────────────────────────
    # Build a view that unions all parquet files safely handling column casing
    parquet_list = ", ".join(f"'{p}'" for p in parquet_files)

    # First, inspect columns across parquet files safely
    sample = con.execute(f"DESCRIBE SELECT * FROM read_parquet([{parquet_list}], union_by_name=true) LIMIT 0").fetchall()
    actual_cols = {row[0].lower(): row[0] for row in sample}
    log.info(f"Parquet columns (lowercased): {list(actual_cols.keys())}")

    def col_expr(lower_name, alias=None, default="NULL", cast="DOUBLE", coalesce_zero=False):
        alias = alias or lower_name
        if lower_name in actual_cols:
            orig = actual_cols[lower_name]
            expr = f'TRY_CAST("{orig}" AS {cast})'
        else:
            expr = f'TRY_CAST({default} AS {cast})'
        if coalesce_zero:
            expr = f'COALESCE({expr}, 0)'
        return f'{expr} AS {alias}'

    # Build bronze SQL dynamically from inspected schema (handles casing differences safely)
    bronze_sql = f"""
    CREATE OR REPLACE VIEW bronze AS
    SELECT
        {col_expr('tpep_pickup_datetime', cast='TIMESTAMP')},
        {col_expr('tpep_dropoff_datetime', cast='TIMESTAMP')},
        {col_expr('passenger_count', cast='DOUBLE')},
        {col_expr('trip_distance', cast='DOUBLE')},
        {col_expr('ratecodeid', alias='ratecode_id', cast='DOUBLE')},
        {col_expr('pulocationid', alias='PULocationID', cast='INTEGER')},
        {col_expr('dolocationid', alias='DOLocationID', cast='INTEGER')},
        {col_expr('payment_type', cast='INTEGER')},
        {col_expr('fare_amount', cast='DOUBLE')},
        {col_expr('extra', cast='DOUBLE')},
        {col_expr('mta_tax', cast='DOUBLE')},
        {col_expr('tip_amount', cast='DOUBLE')},
        {col_expr('tolls_amount', cast='DOUBLE')},
        {col_expr('improvement_surcharge', cast='DOUBLE')},
        {col_expr('total_amount', cast='DOUBLE')},
        {col_expr('congestion_surcharge', cast='DOUBLE', coalesce_zero=True)},
        {col_expr('airport_fee', cast='DOUBLE', coalesce_zero=True)},
        {col_expr('cbd_congestion_fee', cast='DOUBLE', coalesce_zero=True)}
    FROM read_parquet([{parquet_list}], union_by_name=true)
    """
    con.execute(bronze_sql)

    raw_count = con.execute("SELECT COUNT(*) FROM bronze").fetchone()[0]
    log.info(f"Bronze rows loaded: {raw_count:,}")

    # ── 3. Load zone lookup ─────────────────────────────────────────────────────
    con.execute(f"""
    CREATE OR REPLACE TABLE zone_lookup AS
    SELECT
        CAST(LocationID AS INTEGER) AS LocationID,
        Borough AS borough,
        Zone AS zone,
        service_zone
    FROM read_csv_auto('{zone_csv}')
    """)
    log.info(f"Zone lookup loaded: {con.execute('SELECT COUNT(*) FROM zone_lookup').fetchone()[0]} zones")

    # ── 4. Determine target 2-month date range from data ────────────────────────
    # Identify the two primary months represented in the parquet files
    top_months = con.execute("""
        SELECT
            DATE_TRUNC('month', tpep_pickup_datetime)::DATE AS month_start,
            COUNT(*) AS n
        FROM bronze
        WHERE tpep_pickup_datetime IS NOT NULL
          AND YEAR(tpep_pickup_datetime) BETWEEN 2024 AND 2027
        GROUP BY 1
        ORDER BY n DESC
        LIMIT 2
    """).fetchall()
    if not top_months:
        raise ValueError("No valid pickup timestamps found in bronze data.")
    month_starts = sorted(row[0] for row in top_months)
    min_date = month_starts[0]
    max_date = con.execute(f"SELECT LAST_DAY(DATE '{month_starts[-1]}')::DATE").fetchone()[0]
    log.info(f"Target 2-month date range: {min_date} → {max_date}")

    # ── 5. Silver layer: clean & compute derived features ──────────────────────
    con.execute(f"""
    CREATE OR REPLACE VIEW silver AS
    SELECT
        b.*,
        -- Derived features
        date_diff('second', b.tpep_pickup_datetime, b.tpep_dropoff_datetime) / 60.0 AS trip_duration_min,
        CASE
            WHEN b.payment_type = 0 THEN 'Flex Fare'
            WHEN b.payment_type = 1 THEN 'Credit Card'
            WHEN b.payment_type = 2 THEN 'Cash'
            WHEN b.payment_type = 3 THEN 'No Charge'
            WHEN b.payment_type = 4 THEN 'Dispute'
            WHEN b.payment_type = 5 THEN 'Unknown'
            WHEN b.payment_type = 6 THEN 'Voided'
            ELSE 'Unknown'
        END AS payment_label,
        -- Zone joins (always non-null, 'Unknown' as fallback for unmatched IDs and 'N/A' zones)
        CASE WHEN pu.borough IS NULL OR pu.borough IN ('', 'N/A', 'NV') THEN 'Unknown' ELSE pu.borough END AS pu_borough,
        CASE WHEN pu.zone IS NULL OR pu.zone IN ('', 'N/A') THEN 'Unknown' ELSE pu.zone END AS pu_zone,
        CASE WHEN do_z.borough IS NULL OR do_z.borough IN ('', 'N/A', 'NV') THEN 'Unknown' ELSE do_z.borough END AS do_borough,
        CASE WHEN do_z.zone IS NULL OR do_z.zone IN ('', 'N/A') THEN 'Unknown' ELSE do_z.zone END AS do_zone
    FROM bronze b
    LEFT JOIN zone_lookup pu ON b.PULocationID = pu.LocationID
    LEFT JOIN zone_lookup do_z ON b.DOLocationID = do_z.LocationID
    WHERE
        -- Target 2-month date range filter (remove anomalous years and boundary spill)
        b.tpep_pickup_datetime IS NOT NULL
        AND b.tpep_dropoff_datetime IS NOT NULL
        AND CAST(b.tpep_pickup_datetime AS DATE) BETWEEN DATE '{min_date}' AND DATE '{max_date}'
        AND YEAR(b.tpep_dropoff_datetime) BETWEEN 2024 AND 2027
    """)

    # Count after date filter
    after_date = con.execute("SELECT COUNT(*) FROM silver").fetchone()[0]
    dropped_date = raw_count - after_date
    log.info(f"After date filter: {after_date:,} rows (dropped {dropped_date:,})")

    # ── 6. Full silver with all quality filters ─────────────────────────────────
    con.execute("""
    CREATE OR REPLACE VIEW silver_clean AS
    SELECT
        s.*,
        -- Speed (capped at 80 mph)
        LEAST(
            s.trip_distance / (s.trip_duration_min / 60.0),
            80.0
        ) AS avg_speed_mph,
        -- Revenue per mile
        s.total_amount / NULLIF(s.trip_distance, 0) AS revenue_per_mile,
        -- Tip percentage (credit card only, non-negative, capped at 500%)
        CASE
            WHEN s.payment_type = 1 AND s.fare_amount > 0 AND COALESCE(s.tip_amount, 0) >= 0
            THEN LEAST((s.tip_amount / s.fare_amount) * 100.0, 500.0)
            ELSE NULL
        END AS tip_pct,
        -- Congestion zone flag
        CASE
            WHEN COALESCE(s.cbd_congestion_fee, 0) > 0
              OR COALESCE(s.congestion_surcharge, 0) > 0
            THEN 1
            ELSE 0
        END AS is_congestion_zone,
        -- Time features
        CAST(s.tpep_pickup_datetime AS DATE) AS pickup_date,
        EXTRACT(hour FROM s.tpep_pickup_datetime)::INTEGER AS pickup_hour,
        EXTRACT(dow FROM s.tpep_pickup_datetime)::INTEGER AS day_of_week,
        EXTRACT(month FROM s.tpep_pickup_datetime)::INTEGER AS pickup_month
    FROM silver s
    WHERE
        s.trip_duration_min BETWEEN 1 AND 180
        AND s.trip_distance BETWEEN 0.1 AND 100.0
        AND s.fare_amount > 0
        AND s.total_amount > 0
        AND s.total_amount <= 500
    """)

    clean_count = con.execute("SELECT COUNT(*) FROM silver_clean").fetchone()[0]
    dropped_quality = after_date - clean_count
    drop_rate = (raw_count - clean_count) / raw_count * 100 if raw_count > 0 else 0
    log.info(f"Clean silver rows: {clean_count:,} (total dropped: {raw_count - clean_count:,}, {drop_rate:.1f}%)")

    # ── 7. Export Silver CSV (core analytical columns only, <1 GB) ─────────────
    log.info(f"Exporting Silver CSV → {SILVER_CSV}")
    con.execute(f"""
    COPY (
        SELECT
            -- Timestamps (compact)
            CAST(tpep_pickup_datetime AS VARCHAR) AS tpep_pickup_datetime,
            pickup_date,
            CAST(pickup_hour AS TINYINT) AS pickup_hour,
            CAST(day_of_week AS TINYINT) AS day_of_week,
            CAST(pickup_month AS TINYINT) AS pickup_month,
            -- Location IDs (integers are compact)
            CAST(PULocationID AS SMALLINT) AS PULocationID,
            CAST(DOLocationID AS SMALLINT) AS DOLocationID,
            pu_borough, do_borough,
            -- Trip metrics (round to 2 decimals to save space)
            ROUND(trip_distance, 2) AS trip_distance,
            ROUND(trip_duration_min, 1) AS trip_duration_min,
            ROUND(avg_speed_mph, 1) AS avg_speed_mph,
            ROUND(revenue_per_mile, 2) AS revenue_per_mile,
            -- Payment
            CAST(payment_type AS TINYINT) AS payment_type,
            payment_label,
            -- Financials (round to 2 decimals)
            ROUND(fare_amount, 2) AS fare_amount,
            ROUND(tip_amount, 2) AS tip_amount,
            ROUND(tolls_amount, 2) AS tolls_amount,
            ROUND(congestion_surcharge, 2) AS congestion_surcharge,
            ROUND(airport_fee, 2) AS airport_fee,
            ROUND(cbd_congestion_fee, 2) AS cbd_congestion_fee,
            ROUND(total_amount, 2) AS total_amount,
            -- Derived
            ROUND(tip_pct, 1) AS tip_pct,
            CAST(is_congestion_zone AS TINYINT) AS is_congestion_zone
        FROM silver_clean
    ) TO '{str(SILVER_CSV).replace(chr(92), "/")}' (FORMAT CSV, HEADER TRUE)
    """)

    csv_size_mb = SILVER_CSV.stat().st_size / (1024 ** 2)
    log.info(f"Silver CSV size: {csv_size_mb:.1f} MB")
    assert csv_size_mb < 1024, f"Silver CSV exceeds 1 GB: {csv_size_mb:.1f} MB!"

    # ── 8. Export Gold CSVs ─────────────────────────────────────────────────────
    log.info("Exporting Gold CSVs...")

    # gold_daily_kpis.csv
    con.execute(f"""
    COPY (
        SELECT
            pickup_date AS date,
            pu_borough,
            payment_label,
            COUNT(*) AS trip_count,
            SUM(total_amount) AS gross_revenue,
            AVG(total_amount) AS avg_fare,
            AVG(tip_pct) AS avg_tip_pct,
            AVG(revenue_per_mile) AS avg_revenue_per_mile,
            AVG(trip_distance) AS avg_distance,
            AVG(avg_speed_mph) AS avg_speed_mph,
            SUM(COALESCE(cbd_congestion_fee, 0)) AS total_cbd_fee,
            SUM(COALESCE(congestion_surcharge, 0)) AS total_cong_surcharge,
            SUM(COALESCE(cbd_congestion_fee, 0) + COALESCE(congestion_surcharge, 0)) AS total_congestion_fees,
            SUM(fare_amount) AS total_fare,
            SUM(tip_amount) AS total_tips,
            SUM(tolls_amount) AS total_tolls,
            SUM(airport_fee) AS total_airport_fees,
            SUM(is_congestion_zone) AS congestion_trips
        FROM silver_clean
        GROUP BY pickup_date, pu_borough, payment_label
        ORDER BY pickup_date, pu_borough
    ) TO '{str(GOLD_FILES["daily_kpis"]).replace(chr(92), "/")}' (FORMAT CSV, HEADER TRUE)
    """)
    log.info(f"  gold_daily_kpis.csv: {con.execute('SELECT COUNT(*) FROM read_csv_auto(?)  ', [str(GOLD_FILES['daily_kpis'])]).fetchone()[0]:,} rows")

    # gold_hourly_heatmap.csv
    con.execute(f"""
    COPY (
        SELECT
            day_of_week,
            pickup_hour,
            pu_borough,
            COUNT(*) AS trip_count,
            AVG(avg_speed_mph) AS avg_speed_mph,
            AVG(revenue_per_mile) AS avg_revenue_per_mile,
            AVG(total_amount) AS avg_fare,
            SUM(total_amount) AS gross_revenue
        FROM silver_clean
        GROUP BY day_of_week, pickup_hour, pu_borough
        ORDER BY day_of_week, pickup_hour
    ) TO '{str(GOLD_FILES["hourly_heatmap"]).replace(chr(92), "/")}' (FORMAT CSV, HEADER TRUE)
    """)
    log.info(f"  gold_hourly_heatmap.csv done")

    # gold_zone_performance.csv
    con.execute(f"""
    COPY (
        SELECT
            PULocationID,
            pu_borough,
            pu_zone,
            pickup_hour,
            COUNT(*) AS trip_count,
            AVG(fare_amount) AS avg_fare,
            AVG(avg_speed_mph) AS avg_speed_mph,
            AVG(revenue_per_mile) AS avg_revenue_per_mile,
            SUM(is_congestion_zone)::DOUBLE / COUNT(*) * 100.0 AS congestion_share_pct,
            SUM(total_amount) AS gross_revenue
        FROM silver_clean
        GROUP BY PULocationID, pu_borough, pu_zone, pickup_hour
        ORDER BY trip_count DESC
    ) TO '{str(GOLD_FILES["zone_performance"]).replace(chr(92), "/")}' (FORMAT CSV, HEADER TRUE)
    """)
    log.info(f"  gold_zone_performance.csv done")

    # gold_top_corridors.csv (top 100 per pickup borough so cross-filtering always works)
    con.execute(f"""
    COPY (
        WITH corridor_agg AS (
            SELECT
                pu_borough,
                pu_zone,
                do_borough,
                do_zone,
                COUNT(*) AS trip_count,
                AVG(fare_amount) AS avg_fare,
                AVG(trip_distance) AS avg_distance,
                AVG(avg_speed_mph) AS avg_speed_mph,
                SUM(total_amount) AS gross_revenue
            FROM silver_clean
            GROUP BY pu_borough, pu_zone, do_borough, do_zone
        ),
        ranked AS (
            SELECT *,
                ROW_NUMBER() OVER (PARTITION BY pu_borough ORDER BY trip_count DESC) AS rn_bor
            FROM corridor_agg
        )
        SELECT
            pu_borough, pu_zone, do_borough, do_zone,
            trip_count, avg_fare, avg_distance, avg_speed_mph, gross_revenue
        FROM ranked
        WHERE rn_bor <= 100
        ORDER BY trip_count DESC
    ) TO '{str(GOLD_FILES["top_corridors"]).replace(chr(92), "/")}' (FORMAT CSV, HEADER TRUE)
    """)
    log.info(f"  gold_top_corridors.csv done")

    # gold_congestion_impact.csv
    con.execute(f"""
    COPY (
        SELECT
            pickup_date AS date,
            pickup_hour,
            pu_borough,
            is_congestion_zone,
            payment_label,
            COUNT(*) AS trip_count,
            AVG(avg_speed_mph) AS avg_speed_mph,
            SUM(COALESCE(cbd_congestion_fee, 0)) AS total_cbd_fee,
            SUM(COALESCE(congestion_surcharge, 0)) AS total_cong_surcharge,
            SUM(total_amount) AS gross_revenue,
            AVG(tip_pct) AS avg_tip_pct
        FROM silver_clean
        GROUP BY pickup_date, pickup_hour, pu_borough, is_congestion_zone, payment_label
        ORDER BY pickup_date, pickup_hour
    ) TO '{str(GOLD_FILES["congestion_impact"]).replace(chr(92), "/")}' (FORMAT CSV, HEADER TRUE)
    """)
    log.info(f"  gold_congestion_impact.csv done")

    # ── 9. Build audit JSON ─────────────────────────────────────────────────────
    elapsed = time.time() - t0
    audit = {
        "etl_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "parquet_files": [Path(p).name for p in parquet_files],
        "raw_row_count": raw_count,
        "after_date_filter": after_date,
        "clean_row_count": clean_count,
        "dropped_date_filter": dropped_date,
        "dropped_quality_filter": dropped_quality,
        "total_dropped": raw_count - clean_count,
        "drop_rate_pct": round(drop_rate, 2),
        "silver_csv_size_mb": round(csv_size_mb, 2),
        "data_date_range": {"min": str(min_date), "max": str(max_date)},
        "etl_runtime_seconds": round(elapsed, 1),
        "gold_files": {k: str(v) for k, v in GOLD_FILES.items()},
    }

    with open(AUDIT_JSON, "w") as f:
        json.dump(audit, f, indent=2)

    log.info(f"ETL audit saved → {AUDIT_JSON}")
    log.info(f"ETL complete in {elapsed:.1f}s | {clean_count:,} clean rows | {csv_size_mb:.1f} MB silver CSV")

    con.close()
    return audit


if __name__ == "__main__":
    audit = run_etl()
    print(json.dumps(audit, indent=2))
