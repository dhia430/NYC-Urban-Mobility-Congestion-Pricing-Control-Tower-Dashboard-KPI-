"""
src/generate_report_pdf.py
Generates the 6-page M2 Data Science Master Academic Project Report
for the NYC Urban Mobility & Congestion Pricing Control Tower project.
"""

import hashlib
import json
from pathlib import Path

import reportlab.lib.utils as _rl_utils
import reportlab.pdfbase.pdfdoc as _pdfdoc


def _compat_md5(*args, **kwargs):
    kwargs.pop("usedforsecurity", None)
    return hashlib.md5(*args, **kwargs)


_pdfdoc.md5 = _compat_md5
_rl_utils.md5 = _compat_md5

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "outputs" / "report_assets"
AUDIT_JSON = ROOT / "data" / "gold" / "etl_audit.json"
OUT_PDF = ROOT / "outputs" / "NYC_Mobility_Control_Tower_6Page_Report.pdf"

# Clean Academic Palette (Neutral Charcoal / Warm Gray + Amber — No Dark Blue)
INK = colors.HexColor("#1F2937")
INK_DARK = colors.HexColor("#111827")
MUTED = colors.HexColor("#4B5563")
BORDER = colors.HexColor("#D1D5DB")
BG_LIGHT = colors.HexColor("#F9FAFB")
BG_HDR = colors.HexColor("#F3F4F6")
AMBER = colors.HexColor("#D97706")
AMBER_LINE = colors.HexColor("#F59E0B")
AMBER_SOFT = colors.HexColor("#FEF3C7")
SAGE_SOFT = colors.HexColor("#ECFDF5")
SAGE_BORDER = colors.HexColor("#059669")
WHITE = colors.white


def build_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCustom",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=17.5,
            leading=21.5,
            textColor=INK_DARK,
            alignment=TA_LEFT,
        ),
        "subtitle": ParagraphStyle(
            "SubCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=MUTED,
        ),
        "h1": ParagraphStyle(
            "H1Custom",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16.5,
            textColor=INK_DARK,
            spaceBefore=4,
            spaceAfter=5,
        ),
        "h2": ParagraphStyle(
            "H2Custom",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.2,
            leading=13.5,
            textColor=INK,
            spaceBefore=6,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "BodyCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.9,
            leading=12.6,
            textColor=INK,
            alignment=TA_JUSTIFY,
            spaceAfter=4.5,
        ),
        "bullet": ParagraphStyle(
            "BulletCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.7,
            leading=12.2,
            textColor=INK,
            leftIndent=10,
            spaceAfter=3,
        ),
        "callout": ParagraphStyle(
            "CalloutCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12.0,
            textColor=INK_DARK,
        ),
        "kpi_val": ParagraphStyle(
            "KPIVal",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12.2,
            leading=15,
            textColor=INK_DARK,
            alignment=TA_CENTER,
        ),
        "kpi_lbl": ParagraphStyle(
            "KPILbl",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=MUTED,
            alignment=TA_CENTER,
        ),
        "kpi_delta": ParagraphStyle(
            "KPIDelta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.3,
            leading=9.5,
            textColor=MUTED,
            alignment=TA_CENTER,
        ),
        "tbl_hdr": ParagraphStyle(
            "TblHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.0,
            leading=10.2,
            textColor=INK_DARK,
        ),
        "tbl_cell": ParagraphStyle(
            "TblCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.8,
            leading=10.3,
            textColor=INK,
        ),
        "caption": ParagraphStyle(
            "Caption",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=7.7,
            leading=10,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=4,
        ),
    }


def make_medallion_diagram(width=174 * mm, height=40 * mm) -> Drawing:
    """Draw a clean light-toned Medallion Architecture diagram (Raw -> Bronze -> Silver -> Gold -> App)."""
    d = Drawing(width, height)
    boxes = [
        ("RAW PARQUET", "2 Parquet + Zone CSV\n7.12M rows (~120 MB)", colors.HexColor("#F3F4F6")),
        ("BRONZE VIEW", "DuckDB union_by_name\nSchema normalization", colors.HexColor("#E5E7EB")),
        ("SILVER LAYER", "Cleaned CSV (<1 GB)\n6.66M rows | 853.8 MB", colors.HexColor("#FEF3C7")),
        ("5 GOLD CSVs", "Star-Schema Aggs\nFast dashboard loading", colors.HexColor("#FDE68A")),
        ("STREAMLIT APP", "4-Page Plotly UI\n& 300 DPI PNG Export", colors.HexColor("#ECFDF5")),
    ]
    n = len(boxes)
    gap = 6 * mm
    bw = (width - gap * (n - 1)) / n
    bh = 31 * mm
    y = 5 * mm

    for i, (title, sub, fill_col) in enumerate(boxes):
        x = i * (bw + gap)
        d.add(Rect(x, y, bw, bh, rx=4, ry=4, fillColor=fill_col, strokeColor=MUTED, strokeWidth=0.7))
        d.add(Rect(x, y + bh - 2.6 * mm, bw, 2.6 * mm, fillColor=AMBER_LINE, strokeWidth=0))
        d.add(String(x + bw / 2, y + bh - 9.2 * mm, title, textAnchor="middle",
                     fontName="Helvetica-Bold", fontSize=7.3, fillColor=INK_DARK))
        lines = sub.split("\n")
        for li, line in enumerate(lines):
            d.add(String(x + bw / 2, y + bh - (16.0 + li * 5.2) * mm, line, textAnchor="middle",
                         fontName="Helvetica", fontSize=6.4, fillColor=INK))
        if i < n - 1:
            ax1 = x + bw + 0.8 * mm
            ax2 = x + bw + gap - 1.2 * mm
            ym = y + bh / 2
            d.add(Line(ax1, ym, ax2, ym, strokeColor=AMBER, strokeWidth=1.4))
            d.add(Polygon([ax2 - 1.5 * mm, ym + 1.3 * mm, ax2 + 0.6 * mm, ym, ax2 - 1.5 * mm, ym - 1.3 * mm],
                          fillColor=AMBER, strokeWidth=0))
    return d


def styled_table(data, col_widths, st):
    rows = []
    for r_idx, row in enumerate(data):
        style_use = st["tbl_hdr"] if r_idx == 0 else st["tbl_cell"]
        rows.append([Paragraph(str(cell), style_use) for cell in row])
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BG_HDR),
        ("LINEABOVE", (0, 0), (-1, 0), 1.4, INK_DARK),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, AMBER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, BG_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def callout_box(text_html, st, width=174 * mm, bg=AMBER_SOFT, border=AMBER):
    t = Table([[Paragraph(text_html, st["callout"])]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, border),
        ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def draw_header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setStrokeColor(AMBER_LINE)
    canvas.setLineWidth(1.3)
    canvas.line(18 * mm, h - 12 * mm, w - 18 * mm, h - 12 * mm)
    canvas.setFont("Helvetica-Bold", 7.6)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, h - 10.2 * mm, "NYC Urban Mobility & Congestion Pricing Control Tower  —  Data Visualization Project")

    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 13 * mm, w - 18 * mm, 13 * mm)
    canvas.setFont("Helvetica", 7.6)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 9 * mm, "Presented by Dhia Gdara  |  M2 Data Science Master")
    canvas.drawRightString(w - 18 * mm, 9 * mm, f"{doc.page}")
    canvas.restoreState()


def generate_pdf():
    st = build_styles()
    with open(AUDIT_JSON) as f:
        audit = json.load(f)

    W_CONTENT = 174 * mm
    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=17 * mm,
        title="NYC Urban Mobility & Congestion Pricing Control Tower — Data Visualization Project",
        author="Dhia Gdara - M2 Data Science Master",
    )

    story = []

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 1: CONTEXT, PROBLEM STATEMENT & PROJECT OVERVIEW
    # ══════════════════════════════════════════════════════════════════════════
    hero = Table(
        [[
            Paragraph(
                "NYC Urban Mobility &amp; Congestion Pricing Control Tower",
                st["title"],
            )
        ], [
            Paragraph(
                "<b>Data Visualization Project</b><br/>"
                "Presented by <b>Dhia Gdara</b> — <b>M2 Data Science Master</b>",
                st["subtitle"],
            )
        ]],
        colWidths=[W_CONTENT],
    )
    hero.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_HDR),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
        ("LINEBEFORE", (0, 0), (0, -1), 4.0, AMBER_LINE),
        ("LINEBELOW", (0, 1), (-1, 1), 2.0, AMBER),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (0, 0), 11),
        ("BOTTOMPADDING", (0, 1), (0, 1), 10),
    ]))
    story.append(hero)
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph("1. Context, Problem Statement &amp; Overview", st["h1"]))

    story.append(Paragraph(
        "<b>1.1 Urban Mobility Context:</b> Following the introduction of New York City's MTA Congestion Relief Zone toll "
        "(recorded in NYC Taxi &amp; Limousine Commission trip files as <b>cbd_congestion_fee</b> alongside the existing NYS "
        "<b>congestion_surcharge</b>), understanding how congestion fees affect trip volume, traffic speeds, tipping rates, "
        "and driver revenue has become an important data analytics question. Analyzing two consecutive months of NYC Yellow "
        "Taxi records involves more than 7 million rows (~850+ MB uncompressed CSV), which can easily slow down or crash "
        "standard in-memory Python scripts on a student laptop.",
        st["body"],
    ))

    story.append(Paragraph(
        "<b>1.2 Project Objective:</b> In this project, we design and build a complete data pipeline and interactive "
        "dashboard using two monthly TLC Parquet datasets (<b>January 2026</b> and <b>February 2026</b>, totaling 7,124,755 raw trips). "
        "Specifically, the project (1) processes the raw data out-of-core using <b>DuckDB SQL</b>, (2) exports a cleaned "
        "Silver CSV strictly under 1 GB (<b>853.84 MB</b>) together with five pre-aggregated Gold CSV tables, "
        "(3) provides a 4-page <b>Streamlit + Plotly</b> dashboard with Dark/Light modes and a What-If simulation tab, "
        "and (4) verifies data integrity with 36 automated Pytest checks and 300 DPI Matplotlib figures.",
        st["body"],
    ))

    story.append(Paragraph("1.3 Main Dataset KPIs (January – February 2026)", st["h2"]))
    kpi_cards = [
        [
            Paragraph("TOTAL VALID TRIPS", st["kpi_lbl"]),
            Paragraph("GROSS REVENUE", st["kpi_lbl"]),
            Paragraph("REVENUE / MILE", st["kpi_lbl"]),
            Paragraph("AVG CC TIP (%)", st["kpi_lbl"]),
            Paragraph("CONGESTION FEES", st["kpi_lbl"]),
        ],
        [
            Paragraph("6.66M", st["kpi_val"]),
            Paragraph("$199.49M", st["kpi_val"]),
            Paragraph("$8.57/mi", st["kpi_val"]),
            Paragraph("24.8%", st["kpi_val"]),
            Paragraph("$14.20M", st["kpi_val"]),
        ],
        [
            Paragraph("<font color='#DC2626'>-8.8% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#DC2626'>-6.4% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#059669'>+4.2% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#DC2626'>-1.4% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#DC2626'>-9.2% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
        ],
    ]
    kpi_tbl = Table(kpi_cards, colWidths=[W_CONTENT / 5.0] * 5)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
        ("LINEABOVE", (0, 0), (-1, 0), 2.2, AMBER),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 4.5 * mm))

    story.append(Paragraph("1.4 Project Modules &amp; Tools Used", st["h2"]))
    stack_data = [
        ["Component", "Tool / File", "Role in Project"],
        ["Out-of-Core ETL", "DuckDB 0.10.3 (src/etl_pipeline.py)", "Reads raw Parquet + zone lookup; cleans 7.12M rows in 12.3s; creates Silver & Gold CSVs."],
        ["Metrics & Simulator", "Python / Pandas (src/metrics.py)", "Computes weighted KPIs, MoM changes, sidebar filtering, and What-If elasticity equations."],
        ["Interactive Dashboard", "Streamlit + Plotly (app.py)", "4-tab interactive web app with Dark Slate & Light themes and CSV download buttons."],
        ["Charts & Testing", "Matplotlib + Pytest (src/report_exporter.py, tests/)", "Generates 4 static 300 DPI PNG figures + KPI markdown; runs 36 data-quality tests."],
    ]
    story.append(styled_table(stack_data, [34 * mm, 58 * mm, 82 * mm], st))
    story.append(Spacer(1, 5 * mm))

    story.append(callout_box(
        "<b>Main Observation:</b> During Jan–Feb 2026, <b>84.9%</b> of valid Yellow Taxi trips (5.65M out of 6.66M) "
        "incurred a congestion charge, collecting <b>$14.20M</b> in combined municipal fees while recording "
        "<b>30.8% lower average speeds</b> (10.24 mph vs. 14.80 mph outside congestion zones). Separating heavy ETL "
        "in DuckDB from lightweight Gold CSVs lets the interactive dashboard run smoothly on standard hardware.",
        st,
    ))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 2: DATASET SCHEMA & MEDALLION ARCHITECTURE
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("2. Dataset Schema &amp; Medallion Architecture", st["h1"]))

    story.append(Paragraph(
        "<b>2.1 Medallion Pipeline Design:</b> Instead of loading raw Parquet data directly into memory, "
        "<b>src/etl_pipeline.py</b> organizes processing into three Medallion layers inside DuckDB. The <b>Bronze</b> "
        "layer reads all <i>yellow_tripdata_*.parquet</i> files as a single view; the <b>Silver</b> layer normalizes "
        "columns, joins pickup/dropoff zones, filters invalid trips, and writes a CSV under 1 GB; and the <b>Gold</b> "
        "layer saves five compact summary tables used directly by the dashboard.",
        st["body"],
    ))
    story.append(make_medallion_diagram(width=W_CONTENT, height=40 * mm))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("2.2 Schema Normalization &amp; Derived Columns", st["h2"]))
    schema_data = [
        ["Column / Feature", "DuckDB Expression / Source", "Purpose &amp; Cleaning Behavior"],
        ["ratecode_id, airport_fee, cbd_congestion_fee", "DESCRIBE + TRY_CAST (union_by_name=true)", "Handles column casing differences across Parquet files; NULL fees default to 0.0."],
        ["payment_label", "CASE payment_type (0..6)", "Maps numeric codes: 0=Flex Fare, 1=Credit Card, 2=Cash, 3=No Charge, 4=Dispute, 5=Unknown, 6=Voided."],
        ["pu_borough, pu_zone, do_borough, do_zone", "LEFT JOIN taxi_zone_lookup.csv (265 zones)", "Attaches pickup and dropoff zone names; missing/N/A entries map to 'Unknown'."],
        ["trip_duration_min", "date_diff('second', pickup, dropoff) / 60.0", "Trip duration in minutes, filtered to realistic range [1, 180] minutes."],
        ["avg_speed_mph", "LEAST(trip_distance / (duration / 60), 80.0)", "Average trip speed in mph, capped at 80 mph to avoid GPS spikes."],
        ["revenue_per_mile", "total_amount / NULLIF(trip_distance, 0)", "Revenue generated per mile ($/mi); overall average is $8.57/mi."],
        ["tip_pct", "LEAST((tip_amount / fare_amount)*100, 500.0)", "Computed for Credit Card trips only (payment_type=1, fare&gt;0, tip&gt;=0); NULL otherwise."],
        ["is_congestion_zone", "cbd_congestion_fee&gt;0 OR congestion_surcharge&gt;0", "Flag (1 or 0) marking trips charged either the MTA CBD fee or NYS surcharge."],
    ]
    story.append(styled_table(schema_data, [44 * mm, 53 * mm, 77 * mm], st))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("2.3 Gold Layer Tables (Pre-Aggregated CSVs)", st["h2"]))
    gold_data = [
        ["Gold File", "Grouping Keys", "Rows", "Used By"],
        ["gold_daily_kpis.csv", "date, pu_borough, payment_label", "1,530", "Page 1 KPIs, MoM deltas, Daily Trend, Borough chart; Page 3 Revenue Stack."],
        ["gold_hourly_heatmap.csv", "day_of_week, pickup_hour, pu_borough", "1,026", "Page 2 7x24 interactive heatmap (Volume, Weighted Speed, $/mi)."],
        ["gold_zone_performance.csv", "PULocationID, pu_borough, pu_zone, pickup_hour", "5,943", "Page 2 searchable &amp; sortable Top Pickup Zones table."],
        ["gold_top_corridors.csv", "pu_borough, pu_zone, do_borough, do_zone", "538*", "Page 2 Top 15 OD Corridors (Bar &amp; Sankey) — top 100 per pickup borough."],
        ["gold_congestion_impact.csv", "date, pickup_hour, pu_borough, is_congestion_zone, payment_label", "39,624", "Page 1 congestion filter; Page 3 Hourly Speed vs. Fee &amp; Payment Mix."],
    ]
    story.append(styled_table(gold_data, [44 * mm, 58 * mm, 14 * mm, 58 * mm], st))
    story.append(Paragraph("*Selecting the top 100 corridors per pickup borough ensures outer boroughs (Brooklyn, Bronx, Staten Island, EWR) stay populated when filtered.", st["caption"]))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 3: DATA QUALITY AUDIT & CLEANING RULES
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("3. Data Quality Audit &amp; Cleaning Rules", st["h1"]))

    story.append(Paragraph(
        "<b>3.1 Row Attrition &amp; Audit Logging:</b> Raw taxi logs contain erroneous years (such as 2009 or Dec 31 "
        "boundary spillover), zero-second trips, negative fares, and GPS distance outliers. To track every filtered "
        "record transparently, the ETL script logs row counts at each step into <b>data/gold/etl_audit.json</b> and "
        "asserts that the final Silver CSV remains strictly under 1024 MB.",
        st["body"],
    ))

    audit_data = [
        ["Pipeline Stage", "Row Count", "Dropped", "Notes"],
        ["1. Raw Bronze Union (2026-01 + 2026-02 Parquet)", f"{audit['raw_row_count']:,}", "—", "100.00% raw records loaded"],
        ["2. Target 2-Month Date Filter (2026-01-01 to 2026-02-28)", f"{audit['after_date_filter']:,}", f"{audit['dropped_date_filter']:,}", "Removes anomalous years &amp; 10 boundary-spill rows"],
        ["3. Silver Quality Filtering", f"{audit['clean_row_count']:,}", f"{audit['dropped_quality_filter']:,}", f"6.56% total drop rate ({audit['total_dropped']:,} dropped)"],
        ["4. Silver CSV Export (24 core columns)", f"{audit['clean_row_count']:,}", "0", f"Size: {audit['silver_csv_size_mb']:.2f} MB (&lt; 1024 MB), ETL time: {audit['etl_runtime_seconds']:.1f}s"],
    ]
    story.append(styled_table(audit_data, [66 * mm, 26 * mm, 20 * mm, 62 * mm], st))
    story.append(Spacer(1, 4.5 * mm))

    story.append(Paragraph("3.2 Cleaning Rules Applied in Silver Layer", st["h2"]))
    rules_data = [
        ["Cleaning Rule", "SQL Condition", "Why It Is Needed"],
        ["Target 2-Month Window", "CAST(tpep_pickup_datetime AS DATE) BETWEEN '2026-01-01' AND '2026-02-28'", "Keeps only the two target months and removes clock/boundary errors."],
        ["Duration Bounds", "trip_duration_min BETWEEN 1 AND 180", "Excludes accidental &lt;1 min meter taps and &gt;3h unclosed trips."],
        ["Distance Bounds", "trip_distance BETWEEN 0.1 AND 100.0", "Excludes zero-distance stationary fares and odometer outliers."],
        ["Fare &amp; Total Ceiling", "fare_amount &gt; 0 AND total_amount &gt; 0 AND total_amount &lt;= 500", "Removes negative refunds/voids and extreme values above $500."],
        ["Speed &amp; Tip Caps", "avg_speed_mph &lt;= 80; tip_pct &lt;= 500 (CC &amp; tip &gt;= 0)", "Prevents short-duration GPS glitches from skewing averages."],
        ["Non-Null Boroughs", "Fallback 'Unknown' for NULL / 'N/A' / 'NV'", "Ensures zero missing borough labels in charts and tables."],
    ]
    story.append(styled_table(rules_data, [38 * mm, 68 * mm, 68 * mm], st))
    story.append(Spacer(1, 4.5 * mm))

    story.append(Paragraph("3.3 Automated Testing Summary (36 Pytest Checks)", st["h2"]))
    qa_data = [
        ["Test Class", "Tests", "Checks Verified"],
        ["TestGoldFiles", "15", "All 5 Gold CSV files exist, are non-empty, and have no all-null rows."],
        ["TestSilverCSV", "3", "Silver CSV exists, size is 853.84 MB (&lt; 1024 MB), and required columns exist."],
        ["TestDataQuality", "7", "Zero negative fares, zero null boroughs, valid duration/distance/speed/tip bounds."],
        ["TestAuditJSON", "4", "etl_audit.json exists with valid fields, positive clean rows, and drop rate &lt; 50%."],
        ["TestGoldDailyKPIs", "5", "Non-negative revenue, positive trips, parseable dates spanning exactly 2 months."],
        ["TestMetricsAndSimulation", "2", "Verifies What-If simulation formula and presence of all generated report assets."],
    ]
    story.append(styled_table(qa_data, [44 * mm, 14 * mm, 116 * mm], st))
    story.append(Spacer(1, 3.5 * mm))

    story.append(callout_box(
        "<b>Validation Result:</b> Running <i>pytest tests/ -v</i> passes all <b>36 checks</b> in 1.59s. "
        "Streamlit's <i>AppTest</i> also confirms that <i>app.py</i> loads all 4 tabs cleanly in both Dark Slate and "
        "Light modes without runtime errors.",
        st, bg=SAGE_SOFT, border=SAGE_BORDER,
    ))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 4: DASHBOARD VIEWS & INSIGHTS — OVERVIEW & BOROUGHS
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("4. Dashboard Views &amp; Insights — Overview &amp; Boroughs", st["h1"]))

    story.append(Paragraph(
        "<b>4.1 Page 1 — Revenue Pulse &amp; Daily Trends:</b> The first dashboard tab presents 5 KPI cards with "
        "Month-over-Month deltas, a dual-axis daily trend chart, and borough revenue/trip breakdowns. "
        "In <b>January 2026</b>, taxis completed <b>3,481,733 trips</b> ($103.02M, $8.40/mi), compared to "
        "<b>3,175,368 trips</b> in <b>February 2026</b> ($96.46M, $8.75/mi). The <b>-8.8% MoM</b> drop reflects "
        "February having 28 days plus two sharp winter weather dips (Jan 25 and Feb 22), while revenue per mile rose <b>+4.2% MoM</b>.",
        st["body"],
    ))

    fig1_path = ASSETS_DIR / "fig1_daily_trend.png"
    story.append(Image(str(fig1_path), width=W_CONTENT, height=57 * mm))
    story.append(Paragraph("Figure 1: Daily Trip Volume (bars) and Gross Revenue (line) from Jan 1 to Feb 28, 2026.", st["caption"]))

    fig2_path = ASSETS_DIR / "fig2_borough_revenue.png"
    story.append(Image(str(fig2_path), width=W_CONTENT, height=57 * mm))
    story.append(Paragraph("Figure 2: Gross Revenue with $/mi efficiency (left) and Trip Share by Pickup Borough (right).", st["caption"]))

    story.append(Paragraph("4.2 Borough Efficiency &amp; Origin–Destination Corridors", st["h2"]))
    bor_data = [
        ["Borough", "Valid Trips", "Share", "Revenue", "Rev / Mile", "Observed Pattern"],
        ["Manhattan", "5,708,483", "85.8%", "$148.17M", "$10.23/mi", "High-frequency short CBD trips (Upper East Side &amp; Midtown)."],
        ["Queens", "590,731", "8.9%", "$38.34M", "$5.81/mi", "JFK &amp; LaGuardia airport routes (high fares, longer highway miles)."],
        ["Brooklyn", "281,281", "4.2%", "$10.15M", "$6.19/mi", "Residential &amp; bridge commuter pickups."],
        ["Bronx", "67,358", "1.0%", "$2.48M", "$4.70/mi", "Longer cross-borough trips with lower surcharge frequency."],
        ["Unknown / SI / EWR", "9,248", "0.1%", "$0.35M", "$5.76–$11.27/mi", "Staten Island (823 trips), EWR (44 trips), and unmapped zones."],
    ]
    story.append(styled_table(bor_data, [27 * mm, 21 * mm, 14 * mm, 21 * mm, 24 * mm, 67 * mm], st))
    story.append(Spacer(1, 2.5 * mm))
    story.append(Paragraph(
        "<b>Top Corridors (Page 2):</b> Short intra-Manhattan routes lead trip volume, led by <i>Upper East Side South → North</i> "
        "(<b>44,178 trips</b>, avg 1.03 mi, <b>$9.26</b> fare). By contrast, airport corridors generate the highest per-trip "
        "fares: <i>JFK → Outside of NYC</i> (12,990 trips, <b>$100.26</b> avg), <i>JFK → Times Sq</i> (9,058 trips, <b>$71.07</b>), "
        "and <i>LaGuardia → Times Sq</i> (8,270 trips, <b>$50.38</b>).",
        st["body"],
    ))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 5: PEAK-HOUR DEMAND & CONGESTION PRICING ECONOMICS
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("5. Peak-Hour Demand &amp; Congestion Pricing Economics", st["h1"]))

    story.append(Paragraph(
        "<b>5.1 7x24 Demand Heatmap (Page 2):</b> The dashboard heatmap visualizes Trip Volume, weighted Avg Speed (mph), "
        "and Revenue per Mile across day of week and hour. Highest demand occurs on <b>Saturday evenings 18:00–19:00</b> "
        "(<b>82,924</b> and <b>81,151</b> trips) and <b>Thursday at 21:00</b> (<b>76,647</b> trips), while the quietest "
        "window is 03:00–05:00 prior to the 07:00–08:00 morning commute.",
        st["body"],
    ))

    fig3_path = ASSETS_DIR / "fig3_peak_heatmap.png"
    story.append(Image(str(fig3_path), width=W_CONTENT, height=55 * mm))
    story.append(Paragraph("Figure 3: Peak Demand Heatmap by Day of Week and Pickup Hour (all NYC boroughs).", st["caption"]))

    fig4_path = ASSETS_DIR / "fig4_congestion_impact.png"
    story.append(Image(str(fig4_path), width=W_CONTENT, height=74 * mm))
    story.append(Paragraph("Figure 4: Weighted Average Speed in Congestion vs. Non-Congestion Zones (top) and Hourly CBD Fee Collection (bottom).", st["caption"]))

    story.append(Paragraph("5.2 Congestion Speed Slowdown &amp; Fare Breakdown (Page 3)", st["h2"]))
    econ_data = [
        ["Category", "Observed Value", "Key Insight"],
        ["Congestion-Charged Trips", "5,652,755 trips (84.9%)", "Weighted avg speed: 10.24 mph; generates $161.97M gross revenue."],
        ["Non-Congestion Trips", "1,004,346 trips (15.1%)", "Weighted avg speed: 14.80 mph (+44.5% faster than congestion zone)."],
        ["Revenue Components ($199.49M)", "Base $141.99M | Tips $17.96M", "NYS Surcharge $10.66M | MTA CBD Fee $3.55M | Tolls $3.45M | Airport $0.72M."],
        ["Payment Mix (6.66M Trips)", "62.8% CC | 28.2% Flex | 8.1% Cash", "Credit Card trips (4.18M) average 24.8% tip; Flex Fare accounts for 1.88M trips."],
    ]
    story.append(styled_table(econ_data, [44 * mm, 46 * mm, 84 * mm], st))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 6: WHAT-IF SIMULATOR & CONCLUSION
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("6. What-If Decision Support &amp; Conclusion", st["h1"]))

    story.append(Paragraph(
        "<b>6.1 What-If Policy Simulator (Page 4):</b> Page 4 of the dashboard lets users test how changes in congestion "
        "tolls and peak demand affect monthly trip volume, total taxi revenue, and municipal fee revenue. Using "
        "<b>simulate_whatif</b> in <b>src/metrics.py</b>, the model takes three sliders: CBD Fee Adjustment "
        "<b>&#916;f</b> (-$0.75 to +$3.00/trip), Demand Surge <b>s</b> (-20% to +30%), and Price Elasticity "
        "<b>&#949;</b> (-0.50 to 0.00), calibrated on the monthly Jan–Feb 2026 baseline (<b>3,328,551 trips/mo</b>, "
        "<b>$99.74M/mo</b> taxi revenue, <b>$7.10M/mo</b> municipal fees, and <b>$0.63</b> average CBD fee per charged trip):",
        st["body"],
    ))

    story.append(callout_box(
        "<b>Model Formulas:</b><br/>"
        "&bull; Total Demand Change: <b>&#916;D = s + (&#916;f / f<sub>0</sub>) &times; &#949;</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
        "Simulated Trips: <b>T<sub>sim</sub> = max(0, T<sub>0</sub> &times; (1 + &#916;D))</b><br/>"
        "&bull; Simulated Taxi Revenue: <b>R<sub>sim</sub> = T<sub>sim</sub> &times; (R<sub>0</sub>/T<sub>0</sub> + &#916;f)</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
        "Municipal Fee Revenue: <b>C<sub>sim</sub> = T<sub>sim</sub> &times; (C<sub>0</sub>/T<sub>0</sub> + &#916;f)</b>",
        st, bg=BG_HDR, border=AMBER,
    ))
    story.append(Spacer(1, 4.5 * mm))

    story.append(Paragraph("6.2 Tested Policy Scenarios (Monthly Projection)", st["h2"]))
    sim_data = [
        ["Scenario", "Fee Adj (Δf)", "Surge / Elast.", "Sim. Monthly Trips", "Total Taxi Rev.", "Municipal Fees", "Interpretation"],
        ["1. Baseline (Status Quo)", "$0.00", "0% / -0.30", "3.33M (0.0%)", "$99.74M", "$7.10M", "Observed Jan–Feb 2026 monthly mean."],
        ["2. Mild Fee Increase", "+$0.25", "0% / -0.30", "2.93M (-12.0%)", "$88.55M (-$11.19M)", "$6.99M (-$0.12M)", "Elasticity drop reduces rider volume &amp; revenue."],
        ["3. Peak Surge + Hike", "+$0.50", "+15% / -0.25", "3.16M (-4.9%)", "$96.42M (-$3.33M)", "$8.33M (+$1.23M)", "Peak demand offsets toll; +17.4% municipal fees."],
        ["4. Off-Peak Fee Cut", "-$0.25", "+5% / -0.20", "3.76M (+13.0%)", "$111.74M (+$12.00M)", "$7.08M (-$0.02M)", "Boosts trip volume &amp; driver earnings."],
    ]
    story.append(styled_table(sim_data, [31 * mm, 16 * mm, 21 * mm, 24 * mm, 25 * mm, 22 * mm, 35 * mm], st))
    story.append(Spacer(1, 5 * mm))

    story.append(Paragraph("6.3 Main Takeaways", st["h2"]))
    recs = [
        "<b>1. Congestion Pricing Works Best During High Demand:</b> Raising tolls during flat demand (-12.0% trips at +$0.25) lowers total revenue, whereas pairing a modest toll increase (+$0.50) with peak demand surges (+15%) raises municipal revenue by <b>+$1.23M/mo</b> while retaining 95% of trips.",
        "<b>2. Airport vs. CBD Fleet Strategy:</b> Queens airport trips (JFK/LGA) deliver high single-trip fares ($50–$100), whereas Manhattan CBD trips drive volume and $/mi efficiency ($10.23/mi). Balancing dispatch across midday airport runs and Thursday–Saturday evening peaks improves utilization.",
        "<b>3. Out-of-Core Big Data Efficiency:</b> Using DuckDB SQL keeps ETL runtime at 12.3 seconds for 7.12M rows and ensures the Silver CSV (853.84 MB) and Gold tables load rapidly without high RAM usage.",
    ]
    for r in recs:
        story.append(Paragraph(r, st["bullet"]))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("6.4 Conclusion &amp; Future Work", st["h2"]))
    story.append(Paragraph(
        "This project delivers an end-to-end urban mobility analytics pipeline and interactive dashboard covering data "
        "ingestion, automated quality auditing, multi-page Plotly visualization, and policy simulation. In future work, "
        "connecting real-time traffic density estimates (such as YOLOv8s vehicle detection and LWR PDE traffic flow "
        "models) to the congestion simulator could support dynamic, congestion-aware pricing decisions.",
        st["body"],
    ))

    doc.build(story, onFirstPage=draw_header_footer, onLaterPages=draw_header_footer)
    print(f"PDF generated -> {OUT_PDF}")


if __name__ == "__main__":
    generate_pdf()
