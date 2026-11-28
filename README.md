# NYC Urban Mobility & Congestion Pricing Control Tower

> End-to-end **Big Data DuckDB Medallion ETL** (7.12M raw rows → 6.66M clean trips, `<1 GB` Silver CSV) and **4-page interactive Streamlit + Plotly executive dashboard** analyzing NYC Yellow Taxi operations, Congestion Relief Zone pricing, peak-hour flows, and What-If toll scenarios.

---

## Table of Contents

- [Project Overview & Key Results](#project-overview--key-results)
- [Repository Structure](#repository-structure)
- [Medallion Architecture](#medallion-architecture)
- [Prerequisites](#prerequisites)
- [Quickstart Guide (Step-by-Step)](#quickstart-guide-step-by-step)
  - [1. Clone the Repository](#1-clone-the-repository)
  - [2. Create a Virtual Environment & Install Dependencies](#2-create-a-virtual-environment--install-dependencies)
  - [3. Download Raw NYC TLC Data](#3-download-raw-nyc-tlc-data)
  - [4. Run the DuckDB ETL Pipeline](#4-run-the-duckdb-etl-pipeline)
  - [5. Launch the Interactive Dashboard](#5-launch-the-interactive-dashboard)
- [Dashboard Pages & Controls](#dashboard-pages--controls)
- [Testing & Report Generation](#testing--report-generation)
- [Included Report & Visual Assets](#included-report--visual-assets)
- [Troubleshooting](#troubleshooting)

---

## Project Overview & Key Results

Analyzing multi-million-row urban mobility datasets directly in Pandas can quickly exhaust local RAM. This project uses **DuckDB SQL** to process ~7.12M raw NYC TLC Yellow Taxi trip records out-of-core in **~12 seconds**, producing:

1. A quality-cleaned **Silver CSV** (`853.84 MB`, strictly under 1 GB).
2. **5 lightweight Star-Schema Gold CSVs** for sub-second dashboard cross-filtering.
3. A **4-page Executive Control Tower** (`app.py`) with both **Dark Slate** and **Light Executive** themes, dynamic sidebar filters, and filtered CSV exports on every tab.
4. Automated **300 DPI static report figures** (`src/report_exporter.py`), a **6-page technical PDF report** (`src/generate_report_pdf.py`), and **36 Pytest data-quality assertions** (`tests/test_etl.py`).

### Verified Benchmark Snapshot (Jan 1 – Feb 28, 2026)

| Metric | Value |
|--------|-------|
| Raw Bronze Rows | `7,124,755` |
| Clean Silver Rows | `6,657,101` (`6.56%` dropped) |
| Gross Revenue | `$199,487,549` (`$8.57/mi`) |
| Avg Credit Card Tip | `24.8%` |
| Total Congestion Fees Collected | `$14,202,906` |
| Congestion vs. Non-Congestion Speed | `10.24 mph` vs. `14.80 mph` |

---

## Repository Structure

> **Note:** The `data/` directory is excluded from Git so the repository stays lightweight. Running `python src/etl_pipeline.py` regenerates `data/processed/` and `data/gold/` automatically from your downloaded raw files.

```
.
├── app.py                                           # 4-page interactive Streamlit + Plotly dashboard
├── requirements.txt                                 # Python dependencies
├── .gitignore                                       # Ignores data/, caches, and local environments
├── src/
│   ├── __init__.py
│   ├── etl_pipeline.py                              # DuckDB Medallion ETL (Bronze → Silver → Gold + audit JSON)
│   ├── metrics.py                                   # Weighted KPI helpers, MoM deltas, & What-If model
│   ├── report_exporter.py                           # Exports 4 PNGs (300 DPI) + kpi_summary.md
│   └── generate_report_pdf.py                       # Builds the 6-page executive PDF report
├── tests/
│   ├── __init__.py
│   └── test_etl.py                                  # 36 Pytest data-quality, schema & simulation checks
└── outputs/
    ├── NYC_Mobility_Control_Tower_6Page_Report.pdf  # Ready-to-read 6-page engineering report
    └── report_assets/                               # Exported 300 DPI PNG charts + kpi_summary.md
```

---

## Medallion Architecture

```
  data/raw/*.parquet + taxi_zone_lookup.csv
        │
        ▼
  ┌─────────────┐
  │   BRONZE    │  DuckDB zero-copy view (union_by_name=true, casing normalization)
  └──────┬──────┘
         │  Target 2-month window, duration/distance/fare/speed/tip cleaning & zone joins
         ▼
  ┌─────────────┐
  │   SILVER    │  data/processed/nyc_yellow_2m_clean.csv (853.84 MB, < 1 GB)
  └──────┬──────┘
         │  Star-Schema SQL aggregations
         ▼
  ┌─────────────┐
  │  5 GOLD     │  data/gold/{daily_kpis, hourly_heatmap, zone_performance,
  │   CSVs      │             top_corridors, congestion_impact}.csv + etl_audit.json
  └─────────────┘
```

---

## Prerequisites

- **Python 3.8 – 3.12** (Python 3.11+ recommended)
- **~2 GB free disk space** (for raw Parquet inputs + generated Silver/Gold CSVs)
- **Internet connection** only for installing dependencies and downloading the NYC TLC files

---

## Quickstart Guide (Step-by-Step)

### 1. Clone the Repository

```bash
git clone https://github.com/dhia430/NYC-Urban-Mobility-Congestion-Pricing-Control-Tower-Dashboard-KPI-.git
cd NYC-Urban-Mobility-Congestion-Pricing-Control-Tower-Dashboard-KPI-
```

### 2. Create a Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Download Raw NYC TLC Data

Download the following three official files from the [NYC TLC Trip Record Data Portal](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page):

1. **Yellow Taxi Trip Records — January 2026** (or `2025-01`): `yellow_tripdata_2026-01.parquet`
2. **Yellow Taxi Trip Records — February 2026** (or `2025-02`): `yellow_tripdata_2026-02.parquet`
3. **Taxi Zone Lookup Table (CSV)** (bottom of the TLC page): `taxi_zone_lookup.csv`

Create `data/raw/` and place those three files inside it:

**Windows (PowerShell):**
```powershell
New-Item -ItemType Directory -Force data\raw
```

**macOS / Linux:**
```bash
mkdir -p data/raw
```

Your `data/raw/` folder should look like:
```
data/
└── raw/
    ├── taxi_zone_lookup.csv
    ├── yellow_tripdata_2026-01.parquet
    └── yellow_tripdata_2026-02.parquet
```

> **Tip:** `etl_pipeline.py` auto-detects any `yellow_tripdata_*.parquet` files in `data/raw/` and automatically locks onto the two primary calendar months found in those files.

### 4. Run the DuckDB ETL Pipeline

```bash
python src/etl_pipeline.py
```

This command:
- Reads and normalizes the Parquet files and zone lookup table via DuckDB
- Applies all Silver data-quality filters and computes derived features (`trip_duration_min`, `avg_speed_mph`, `revenue_per_mile`, `tip_pct`, `is_congestion_zone`)
- Exports `data/processed/nyc_yellow_2m_clean.csv` (asserting size `< 1024 MB`)
- Exports the 5 Gold CSVs and `data/gold/etl_audit.json`

### 5. Launch the Interactive Dashboard

```bash
streamlit run app.py
```

Streamlit will open **http://localhost:8501** in your browser automatically.

---

## Dashboard Pages & Controls

### Global Sidebar Filters (Persistent Across All Pages)
- **Executive Theme**: Switch live between **Dark Slate** and **Light Executive** (`NYC Slate + Taxi Amber #F59E0B`).
- **Date Range**: Filter any window within the loaded 2-month dataset.
- **Pickup Borough**: Multi-select across `Manhattan`, `Queens`, `Brooklyn`, `Bronx`, `Staten Island`, `EWR`, and `Unknown`.
- **Payment Type**: Filter by `Credit Card`, `Flex Fare`, `Cash`, `Dispute`, `No Charge`.
- **Congestion Zone**: Toggle `All Trips`, `Congestion-Charged Only`, or `Non-Congestion`.

### 4 Interactive Tabs
| Tab | Visuals & Features |
|-----|--------------------|
| **1. Executive Overview** | 5 KPI cards with Month-over-Month (MoM) deltas, dual-axis Daily Volume vs. Gross Revenue chart, Borough Revenue (`$/mi` annotated) & Trip Share donut, and expandable ETL Data Quality Audit. |
| **2. Urban Demand & Flows** | 7×24 Heatmap (`Trip Volume`, weighted `Avg Speed`, weighted `Revenue per Mile`), Top 15 Origin–Destination Corridors (**Horizontal Bar** or **Sankey Flow** highlighting Airport vs. Midtown flows), and searchable/sortable Top Pickup Zones table. |
| **3. Congestion Pricing** | Stacked Bar / Area chart of 6 revenue components (`Base Fare`, `Tips`, `Tolls`, `MTA Congestion Relief Fee`, `NYS Congestion Surcharge`, `Airport Fees`), Hourly Speed vs. CBD Fee comparison, and Payment Mix + Credit Card Tip % by hour. |
| **4. What-If Simulator** | Policy sliders for CBD Fee Adjustment (`-$0.75` to `+$3.00`), Peak Demand Surge (`-20%` to `+30%`), and Price Elasticity (`-0.50` to `0.00`) with Monthly/Full-Period horizon toggle and 3-facet Baseline vs. Simulated comparison. |

Every tab includes a **Download Filtered Gold Data (CSV)** button.

---

## Testing & Report Generation

After running the ETL pipeline:

1. **Run the automated Pytest suite (36 checks):**
   ```bash
   pytest tests/ -v
   ```
2. **Regenerate the 4 static 300 DPI PNG figures + KPI summary markdown:**
   ```bash
   python src/report_exporter.py
   ```
3. **Regenerate the 6-page executive PDF report:**
   ```bash
   python src/generate_report_pdf.py
   ```

---

## Included Report & Visual Assets

Even before downloading the raw dataset, you can preview the pre-generated deliverables directly in `outputs/`:
- **6-Page Engineering Report**: [`outputs/NYC_Mobility_Control_Tower_6Page_Report.pdf`](outputs/NYC_Mobility_Control_Tower_6Page_Report.pdf)
- **KPI Summary Table**: [`outputs/report_assets/kpi_summary.md`](outputs/report_assets/kpi_summary.md)
- **300 DPI Figures**: [`outputs/report_assets/`](outputs/report_assets/) (`fig1_daily_trend.png` through `fig4_congestion_impact.png`)

---

## Troubleshooting

- **"Gold data not found" error in Streamlit**: Make sure you placed the 3 raw TLC files in `data/raw/` and ran `python src/etl_pipeline.py` before `streamlit run app.py`.
- **Port `8501` already in use**: Launch on another port via `streamlit run app.py --server.port 8502`.
- **PowerShell activation blocked on Windows**: Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate `.venv\Scripts\Activate.ps1`.
- **Memory issues**: Ensure you run `src/etl_pipeline.py` as-is — DuckDB executes aggregations out-of-core so the Streamlit app only loads the small `data/gold/*.csv` files (`< 5 MB` total).
