"""
src/generate_report_pdf.py
Generates the publication-grade 6-page Academic & Executive Engineering Report
for the NYC Urban Mobility & Congestion Pricing Control Tower project.
"""

import hashlib
import json
import sys
from pathlib import Path

import reportlab.lib.utils as _rl_utils
import reportlab.pdfbase.pdfdoc as _pdfdoc


def _compat_md5(*args, **kwargs):
    kwargs.pop("usedforsecurity", None)
    return hashlib.md5(*args, **kwargs)


_pdfdoc.md5 = _compat_md5
_rl_utils.md5 = _compat_md5

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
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

# Palette: NYC Slate + Taxi Amber
SLATE_900 = colors.HexColor("#0F172A")
SLATE_800 = colors.HexColor("#1E293B")
SLATE_600 = colors.HexColor("#475569")
SLATE_300 = colors.HexColor("#CBD5E1")
SLATE_100 = colors.HexColor("#F1F5F9")
SLATE_50 = colors.HexColor("#F8FAFC")
AMBER = colors.HexColor("#F59E0B")
AMBER_DARK = colors.HexColor("#B45309")
AMBER_SOFT = colors.HexColor("#FEF3C7")
CYAN = colors.HexColor("#0891B2")
GREEN = colors.HexColor("#059669")
ROSE = colors.HexColor("#E11D48")
WHITE = colors.white


def build_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCustom",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=23,
            textColor=WHITE,
            alignment=TA_LEFT,
        ),
        "subtitle": ParagraphStyle(
            "SubCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#E2E8F0"),
        ),
        "page_tag": ParagraphStyle(
            "PageTag",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=AMBER_DARK,
            spaceAfter=2,
        ),
        "h1": ParagraphStyle(
            "H1Custom",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=17,
            textColor=SLATE_900,
            spaceBefore=4,
            spaceAfter=5,
        ),
        "h2": ParagraphStyle(
            "H2Custom",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=13.5,
            textColor=SLATE_800,
            spaceBefore=6,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "BodyCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.8,
            leading=12.4,
            textColor=SLATE_800,
            alignment=TA_JUSTIFY,
            spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "BulletCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.8,
            textColor=SLATE_800,
            leftIndent=10,
            spaceAfter=2.5,
        ),
        "callout": ParagraphStyle(
            "CalloutCustom",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.4,
            leading=11.8,
            textColor=SLATE_900,
        ),
        "kpi_val": ParagraphStyle(
            "KPIVal",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=15,
            textColor=SLATE_900,
            alignment=TA_CENTER,
        ),
        "kpi_lbl": ParagraphStyle(
            "KPILbl",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=SLATE_600,
            alignment=TA_CENTER,
        ),
        "kpi_delta": ParagraphStyle(
            "KPIDelta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.3,
            leading=9.5,
            textColor=SLATE_600,
            alignment=TA_CENTER,
        ),
        "tbl_hdr": ParagraphStyle(
            "TblHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.9,
            leading=10,
            textColor=WHITE,
        ),
        "tbl_cell": ParagraphStyle(
            "TblCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.8,
            leading=10.2,
            textColor=SLATE_800,
        ),
        "caption": ParagraphStyle(
            "Caption",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=7.6,
            leading=10,
            textColor=SLATE_600,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=4,
        ),
    }


def make_medallion_diagram(width=174 * mm, height=44 * mm) -> Drawing:
    """Draw a clean vector Medallion Architecture diagram (Raw -> Bronze -> Silver -> Gold -> UI)."""
    d = Drawing(width, height)
    boxes = [
        ("RAW PARQUET", "2 Parquet + Zone CSV\n7.12M rows (~120 MB)", SLATE_800),
        ("BRONZE VIEW", "DuckDB union_by_name\nSchema normalization", colors.HexColor("#334155")),
        ("SILVER LAYER", "Cleaned CSV (<1 GB)\n6.66M rows | 853.8 MB", colors.HexColor("#B45309")),
        ("5 GOLD CSVs", "Star-Schema Aggs\nSub-sec dashboard load", CYAN),
        ("CONTROL TOWER", "4-Page Streamlit + Plotly\n& 300 DPI PNG Export", GREEN),
    ]
    n = len(boxes)
    gap = 6 * mm
    bw = (width - gap * (n - 1)) / n
    bh = 32 * mm
    y = 6 * mm

    for i, (title, sub, col) in enumerate(boxes):
        x = i * (bw + gap)
        d.add(Rect(x, y, bw, bh, rx=4, ry=4, fillColor=col, strokeColor=SLATE_900, strokeWidth=0.6))
        d.add(Rect(x, y + bh - 3 * mm, bw, 3 * mm, fillColor=AMBER, strokeWidth=0))
        d.add(String(x + bw / 2, y + bh - 9.5 * mm, title, textAnchor="middle",
                     fontName="Helvetica-Bold", fontSize=7.2, fillColor=WHITE))
        lines = sub.split("\n")
        for li, line in enumerate(lines):
            d.add(String(x + bw / 2, y + bh - (16.5 + li * 5.2) * mm, line, textAnchor="middle",
                         fontName="Helvetica", fontSize=6.3, fillColor=colors.HexColor("#F1F5F9")))
        if i < n - 1:
            ax1 = x + bw + 0.8 * mm
            ax2 = x + bw + gap - 1.2 * mm
            ym = y + bh / 2
            d.add(Line(ax1, ym, ax2, ym, strokeColor=AMBER_DARK, strokeWidth=1.5))
            d.add(Polygon([ax2 - 1.5 * mm, ym + 1.4 * mm, ax2 + 0.6 * mm, ym, ax2 - 1.5 * mm, ym - 1.4 * mm],
                          fillColor=AMBER_DARK, strokeWidth=0))
    return d


def styled_table(data, col_widths, st):
    rows = []
    for r_idx, row in enumerate(data):
        style_use = st["tbl_hdr"] if r_idx == 0 else st["tbl_cell"]
        rows.append([Paragraph(str(cell), style_use) for cell in row])
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SLATE_900),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, SLATE_50]),
        ("GRID", (0, 0), (-1, -1), 0.4, SLATE_300),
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
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, border),
        ("BOX", (0, 0), (-1, -1), 0.4, SLATE_300),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def draw_header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    # Top slim accent line
    canvas.setStrokeColor(AMBER)
    canvas.setLineWidth(1.5)
    canvas.line(18 * mm, h - 12 * mm, w - 18 * mm, h - 12 * mm)
    canvas.setFont("Helvetica-Bold", 7.5)
    canvas.setFillColor(SLATE_600)
    canvas.drawString(18 * mm, h - 10.2 * mm, "ENSIT DATA VISUALIZATION PROJECT — NYC URBAN MOBILITY & CONGESTION PRICING CONTROL TOWER")

    # Footer
    canvas.setStrokeColor(SLATE_300)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 13 * mm, w - 18 * mm, 13 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(SLATE_600)
    canvas.drawString(18 * mm, 9 * mm, "Author: Dhia Gdara (ENSIT)  |  Dataset: NYC TLC Yellow Taxi (Jan–Feb 2026, 6.66M Clean Trips)")
    canvas.drawRightString(w - 18 * mm, 9 * mm, f"Page {doc.page} of 6")
    canvas.restoreState()


def generate_pdf():
    st = build_styles()
    with open(AUDIT_JSON) as f:
        audit = json.load(f)

    W_CONTENT = 174 * mm  # A4 width (210mm) - 2*18mm margins
    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=17 * mm,
        title="NYC Urban Mobility & Congestion Pricing Control Tower — Technical Report",
        author="Dhia Gdara (ENSIT)",
    )

    story = []

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 1: CONTEXT & PROBLEM STATEMENT
    # ══════════════════════════════════════════════════════════════════════════
    hero = Table(
        [[
            Paragraph(
                "NYC Urban Mobility &amp; Congestion Pricing<br/>Control Tower",
                st["title"],
            )
        ], [
            Paragraph(
                "End-to-End Big Data DuckDB Medallion ETL (&lt;1 GB CSV) &amp; Interactive Executive Decision-Support Application<br/>"
                "<b>Author:</b> Dhia Gdara (ENSIT) &nbsp;|&nbsp; <b>Window:</b> Jan 1 – Feb 28, 2026 &nbsp;|&nbsp; <b>Scale:</b> 7.12M Raw / 6.66M Clean Trips",
                st["subtitle"],
            )
        ]],
        colWidths=[W_CONTENT],
    )
    hero.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SLATE_900),
        ("LINEBELOW", (0, 1), (-1, 1), 3.5, AMBER),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (0, 0), 11),
        ("BOTTOMPADDING", (0, 1), (0, 1), 10),
    ]))
    story.append(hero)
    story.append(Spacer(1, 5 * mm))

    story.append(Paragraph("SECTION 1 — PAGE 1 OF 6", st["page_tag"]))
    story.append(Paragraph("1. Context, Problem Statement &amp; Executive Summary", st["h1"]))

    story.append(Paragraph(
        "<b>1.1 Urban Mobility Context:</b> In January 2025, New York City introduced the MTA Congestion Relief Zone toll "
        "(captured in NYC Taxi &amp; Limousine Commission records via <b>cbd_congestion_fee</b> alongside the existing NYS "
        "<b>congestion_surcharge</b>). Evaluating how congestion pricing reshapes trip demand, corridor speeds, tipping "
        "behavior, and municipal vs. fleet revenues requires analyzing millions of trip records across consecutive months. "
        "Standard in-memory BI scripts struggle when loading 7+ million records (~850+ MB uncompressed CSV) directly into Pandas "
        "on commodity laptops, causing high RAM pressure and sluggish dashboard interactions.",
        st["body"],
    ))

    story.append(Paragraph(
        "<b>1.2 Engineering Problem Statement:</b> This project builds a production-grade, end-to-end decision-support system "
        "that (1) processes two consecutive monthly TLC Yellow Taxi Parquet slices (<b>2026-01</b> and <b>2026-02</b>, 7,124,755 raw trips) "
        "out-of-core using <b>DuckDB SQL</b>, (2) exports a strictly sub-1 GB cleaned Silver CSV (<b>853.84 MB</b>) and five pre-aggregated "
        "Star-Schema Gold CSVs for sub-second interactive filtering, (3) delivers a 4-page <b>Streamlit + Plotly</b> Control Tower "
        "with Light/Dark executive themes and a real-time <b>What-If Policy Simulator</b>, and (4) automates 300 DPI static report assets "
        "and 36 Pytest data-quality assertions.",
        st["body"],
    ))

    story.append(Paragraph("1.3 Executive KPI Snapshot (Jan–Feb 2026)", st["h2"]))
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
            Paragraph("<font color='#E11D48'>-8.8% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#E11D48'>-6.4% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#059669'>+4.2% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#E11D48'>-1.4% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
            Paragraph("<font color='#E11D48'>-9.2% MoM</font> (Feb vs Jan)", st["kpi_delta"]),
        ],
    ]
    kpi_tbl = Table(kpi_cards, colWidths=[W_CONTENT / 5.0] * 5)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SLATE_50),
        ("LINEABOVE", (0, 0), (-1, 0), 2.5, AMBER),
        ("BOX", (0, 0), (-1, -1), 0.5, SLATE_300),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, SLATE_300),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("1.4 Technology Stack &amp; Project Deliverables", st["h2"]))
    stack_data = [
        ["Layer", "Technology / Artifact", "Engineering Responsibility"],
        ["Out-of-Core ETL", "DuckDB 0.10.3 (src/etl_pipeline.py)", "Reads raw Parquet + CSV lookup; cleans 7.12M rows in 12.3s; exports Silver & Gold CSVs."],
        ["Domain Metrics", "Python / Pandas (src/metrics.py)", "Weighted KPI aggregations, MoM deltas, global filters, and elasticity What-If model."],
        ["Executive BI UI", "Streamlit + Plotly (app.py)", "4-page dashboard with Dark Slate / Light Executive themes and CSV export on every tab."],
        ["Report & QA", "Matplotlib + Pytest (src/report_exporter.py, tests/)", "Generates 4 static 300 DPI PNGs + kpi_summary.md; validates 36 automated QA tests."],
    ]
    story.append(styled_table(stack_data, [32 * mm, 56 * mm, 86 * mm], st))
    story.append(Spacer(1, 4 * mm))

    story.append(callout_box(
        "<b>Key Analytical Thesis:</b> Across Jan–Feb 2026, <b>84.9%</b> of all valid Yellow Taxi trips (5.65M of 6.66M) "
        "incurred a congestion charge, generating <b>$14.20M</b> in combined municipal surcharges while experiencing "
        "<b>30.8% slower average speeds</b> (10.24 mph vs. 14.80 mph outside congestion zones). Coupling this Star-Schema "
        "BI layer with real-time traffic models (e.g., YOLOv8s + LWR PDEs) bridges operational traffic state estimation "
        "with executive revenue &amp; policy simulation.",
        st,
    ))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 2: DATASET SCHEMA & MEDALLION ARCHITECTURE
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("SECTION 2 — PAGE 2 OF 6", st["page_tag"]))
    story.append(Paragraph("2. Dataset Schema &amp; DuckDB Medallion Architecture", st["h1"]))

    story.append(Paragraph(
        "<b>2.1 Medallion Pipeline Architecture:</b> Rather than loading raw Parquet files into Pandas RAM, "
        "<b>src/etl_pipeline.py</b> executes a three-stage Medallion pipeline inside an embedded DuckDB engine. "
        "Bronze creates a zero-copy SQL view across all <i>yellow_tripdata_*.parquet</i> files; Silver applies "
        "schema normalization, zone joins, and quality filtering before streaming a compact CSV (&lt;1 GB); "
        "Gold materializes five domain-specific aggregate tables for sub-second UI responsiveness.",
        st["body"],
    ))
    story.append(make_medallion_diagram(width=W_CONTENT, height=40 * mm))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("2.2 Schema Normalization &amp; Derived Analytical Features", st["h2"]))
    schema_data = [
        ["Column / Feature", "Source / Formula", "Normalization &amp; Business Meaning"],
        ["ratecode_id, airport_fee, cbd_congestion_fee", "DESCRIBE + TRY_CAST via union_by_name=true", "Resolves casing drift across monthly TLC Parquet releases; NULL fee columns default to 0.0."],
        ["payment_label", "CASE payment_type (0..6)", "0=Flex Fare (28.2%), 1=Credit Card (62.8%), 2=Cash (8.1%), 3=No Charge, 4=Dispute, 5=Unknown, 6=Voided."],
        ["pu_borough, pu_zone, do_borough, do_zone", "LEFT JOIN taxi_zone_lookup.csv (265 zones)", "Maps PULocationID &amp; DOLocationID; normalizes NULL / '' / 'N/A' / 'NV' to 'Unknown' (zero nulls)."],
        ["trip_duration_min", "date_diff('second', pickup, dropoff) / 60.0", "Exact trip elapsed minutes; filtered to [1, 180] min."],
        ["avg_speed_mph", "LEAST(trip_distance / (duration / 60), 80.0)", "Average trip speed in mph, capped at 80 mph to prevent GPS-spike skew."],
        ["revenue_per_mile", "total_amount / NULLIF(trip_distance, 0)", "Yield per mile ($/mi); overall fleet average is $8.57/mi ($10.23/mi in Manhattan)."],
        ["tip_pct", "LEAST((tip_amount / fare_amount)*100, 500.0)", "Computed strictly for Credit Card trips (payment_type=1, fare_amount&gt;0, tip_amount&gt;=0); NULL otherwise."],
        ["is_congestion_zone", "cbd_congestion_fee&gt;0 OR congestion_surcharge&gt;0", "Binary flag (1/0) identifying trips subject to MTA CBD relief fee or NYS congestion surcharge."],
    ]
    story.append(styled_table(schema_data, [44 * mm, 52 * mm, 78 * mm], st))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("2.3 Star-Schema Gold Layer (5 Pre-Aggregated Tables)", st["h2"]))
    gold_data = [
        ["Gold CSV File", "Group Keys", "Rows", "Primary Dashboard Consumer"],
        ["gold_daily_kpis.csv", "date, pu_borough, payment_label", "1,530", "Page 1 KPIs, MoM deltas, Daily Trend, Borough Share; Page 3 Revenue Stack."],
        ["gold_hourly_heatmap.csv", "day_of_week, pickup_hour, pu_borough", "1,026", "Page 2 7x24 interactive heatmap (Trip Volume, Weighted Speed, $/mi)."],
        ["gold_zone_performance.csv", "PULocationID, pu_borough, pu_zone, pickup_hour", "5,943", "Page 2 searchable &amp; sortable Top Pickup Zones table."],
        ["gold_top_corridors.csv", "pu_borough, pu_zone, do_borough, do_zone", "538*", "Page 2 Top 15 OD Corridors (Bar &amp; Sankey) — top 100 per pickup borough."],
        ["gold_congestion_impact.csv", "date, pickup_hour, pu_borough, is_congestion_zone, payment_label", "39,624", "Page 1 Congestion cross-filter; Page 3 Speed vs. Fee &amp; Payment Mix."],
    ]
    story.append(styled_table(gold_data, [44 * mm, 58 * mm, 14 * mm, 58 * mm], st))
    story.append(Paragraph("*Top 100 corridors per pickup borough ensures outer-borough cross-filtering (Brooklyn, Bronx, Staten Island, EWR) always remains populated.", st["caption"]))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 3: DATA QUALITY AUDIT & CLEANING RULES
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("SECTION 3 — PAGE 3 OF 6", st["page_tag"]))
    story.append(Paragraph("3. Data Quality Audit, Cleaning Rules &amp; Automated Validation", st["h1"]))

    story.append(Paragraph(
        "<b>3.1 Quantitative Data Quality Audit:</b> Raw TLC trip logs routinely contain sensor anomalies, reversed "
        "timestamps, negative test adjustments, and stray out-of-window dates (e.g., 2009 or 2025-12-31 boundary spill). "
        "Every ETL run logs exact row attrition counts to <b>data/gold/etl_audit.json</b> and enforces a strict "
        "&lt;1024 MB ceiling on the unified Silver CSV.",
        st["body"],
    ))

    audit_data = [
        ["Audit Stage", "Row Count", "Dropped", "Share / Notes"],
        ["1. Raw Bronze Union (2026-01 + 2026-02 Parquet)", f"{audit['raw_row_count']:,}", "—", "100.00% baseline input records"],
        ["2. Target 2-Month Date Filter (2026-01-01 to 2026-02-28)", f"{audit['after_date_filter']:,}", f"{audit['dropped_date_filter']:,}", "Removes anomalous years &amp; 10 boundary-spill rows"],
        ["3. Silver Quality Cleaning Rules", f"{audit['clean_row_count']:,}", f"{audit['dropped_quality_filter']:,}", f"6.56% total attrition ({audit['total_dropped']:,} rows dropped)"],
        ["4. Unified Silver CSV Export (24 core columns)", f"{audit['clean_row_count']:,}", "0", f"Size: {audit['silver_csv_size_mb']:.2f} MB (&lt; 1024 MB limit), Runtime: {audit['etl_runtime_seconds']:.1f}s"],
    ]
    story.append(styled_table(audit_data, [66 * mm, 26 * mm, 20 * mm, 62 * mm], st))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("3.2 Silver Layer Cleaning Rules &amp; Rationale", st["h2"]))
    rules_data = [
        ["Rule / Constraint", "SQL Predicate", "Engineering &amp; Domain Rationale"],
        ["Target 2-Month Window", "CAST(tpep_pickup_datetime AS DATE) BETWEEN '2026-01-01' AND '2026-02-28'", "Auto-detects top 2 months in Bronze; eliminates 2009/2099 clock glitches &amp; Dec 31 spillover."],
        ["Valid Trip Duration", "trip_duration_min BETWEEN 1 AND 180", "Drops sub-minute accidental meter starts and &gt;3h unclosed shifts."],
        ["Valid Trip Distance", "trip_distance BETWEEN 0.1 AND 100.0", "Eliminates zero-distance stationary charges and GPS odometer outliers (&gt;100 mi)."],
        ["Fare &amp; Total Bounds", "fare_amount &gt; 0 AND total_amount &gt; 0 AND total_amount &lt;= 500", "Removes refunds/voids/chargebacks and extreme data-entry errors above $500."],
        ["Speed &amp; Tip Sanity Caps", "avg_speed_mph &lt;= 80; tip_pct &lt;= 500 (CC &amp; tip &gt;= 0)", "Prevents 1-second GPS jumps from inflating corridor speeds or mean tip percentages."],
        ["Non-Null Zone Mapping", "Fallback 'Unknown' for NULL / 'N/A' / 'NV'", "Guarantees zero null pu_borough or do_borough values across all Gold tables."],
    ]
    story.append(styled_table(rules_data, [38 * mm, 66 * mm, 70 * mm], st))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("3.3 Automated Test Suite &amp; UI Verification (36 Pytest Checks Passing)", st["h2"]))
    qa_data = [
        ["Test Suite Class", "Tests", "Verified Invariants"],
        ["TestGoldFiles", "15", "All 5 Gold CSVs exist, are non-empty, and contain zero fully-null rows."],
        ["TestSilverCSV", "3", "Silver CSV exists, size is 853.84 MB (&lt; 1024 MB), and all required columns exist."],
        ["TestDataQuality", "7", "Zero negative fares/totals, zero null boroughs, valid duration/distance/speed/tip_pct/total bounds."],
        ["TestAuditJSON", "4", "etl_audit.json exists, has required schema fields, clean_row_count &gt; 0, drop_rate &lt; 50%."],
        ["TestGoldDailyKPIs", "5", "Non-negative revenue, positive trip counts, valid dates across exactly 2 target months."],
        ["TestMetricsAndSimulation", "2", "Elasticity What-If math verified; all 4 PNGs + kpi_summary.md exist and are non-empty."],
    ]
    story.append(styled_table(qa_data, [44 * mm, 14 * mm, 116 * mm], st))
    story.append(Spacer(1, 3 * mm))

    story.append(callout_box(
        "<b>End-to-End Runtime Verification:</b> In addition to <b>36/36 Pytest</b> passes (1.59s), Streamlit's "
        "<b>AppTest</b> framework executed <i>app.py</i> end-to-end across all <b>4 tabs</b> in both <b>Dark Slate</b> "
        "and <b>Light Executive</b> themes with zero exceptions, and live server startup returned HTTP <b>200 ok</b>.",
        st, bg=SLATE_100, border=CYAN,
    ))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 4: DASHBOARD VIEWS & BUSINESS INSIGHTS — PART I (OVERVIEW & BOROUGHS)
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("SECTION 4 — PAGE 4 OF 6", st["page_tag"]))
    story.append(Paragraph("4. Dashboard Views &amp; Business Insights — Executive Overview &amp; Borough Flows", st["h1"]))

    story.append(Paragraph(
        "<b>4.1 Page 1 — Executive Overview &amp; Revenue Pulse:</b> The landing view displays 5 KPI cards with "
        "Month-over-Month (MoM) deltas, a dual-axis daily volume/revenue chart, borough breakdowns, and an expandable "
        "ETL audit panel. In <b>January 2026</b>, the fleet logged <b>3,481,733 trips</b> ($103.02M revenue, $8.40/mi), "
        "while <b>February 2026</b> (28 days) recorded <b>3,175,368 trips</b> ($96.46M revenue, $8.75/mi) — reflecting "
        "an <b>-8.8% MoM</b> trip drop driven by calendar length and winter storms (sharp dips on Jan 25 and Feb 22), "
        "partially offset by a <b>+4.2% MoM</b> rise in revenue per mile.",
        st["body"],
    ))

    fig1_path = ASSETS_DIR / "fig1_daily_trend.png"
    story.append(Image(str(fig1_path), width=W_CONTENT, height=57 * mm))
    story.append(Paragraph("Figure 1: Daily Trip Volume (bars) vs. Gross Revenue (line) across Jan 1 – Feb 28, 2026 (300 DPI export).", st["caption"]))

    fig2_path = ASSETS_DIR / "fig2_borough_revenue.png"
    story.append(Image(str(fig2_path), width=W_CONTENT, height=57 * mm))
    story.append(Paragraph("Figure 2: Gross Revenue with $/mi efficiency (left) and Trip Share distribution (right) by NYC Pickup Borough.", st["caption"]))

    story.append(Paragraph("4.2 Borough Yield &amp; Top Origin–Destination Corridor Insights", st["h2"]))
    bor_data = [
        ["Borough", "Valid Trips", "Trip Share", "Gross Revenue", "Rev / Mile", "Key Structural Driver"],
        ["Manhattan", "5,708,483", "85.8%", "$148.17M", "$10.23/mi", "High-density short CBD hops (Upper East Side &amp; Midtown Center)."],
        ["Queens", "590,731", "8.9%", "$38.34M", "$5.81/mi", "JFK &amp; LaGuardia airport trunk routes (high ticket, longer highway miles)."],
        ["Brooklyn", "281,281", "4.2%", "$10.15M", "$6.19/mi", "Outer-borough residential &amp; East River bridge commuter flows."],
        ["Bronx", "67,358", "1.0%", "$2.48M", "$4.70/mi", "Longer cross-borough trips with lower surcharge density."],
        ["Unknown / SI / EWR", "9,248", "0.1%", "$0.35M", "$5.76–$11.27/mi", "Staten Island (823 trips), Newark Airport (44 trips, $11.27/mi), &amp; unmapped."],
    ]
    story.append(styled_table(bor_data, [27 * mm, 21 * mm, 17 * mm, 22 * mm, 22 * mm, 65 * mm], st))
    story.append(Spacer(1, 2.5 * mm))
    story.append(Paragraph(
        "<b>Corridor Dichotomy (Page 2):</b> The top intra-Manhattan corridor (<i>Upper East Side South → North</i>) leads "
        "volume with <b>44,178 trips</b> averaging just <b>1.03 mi</b> and <b>$9.26</b> fare. Conversely, airport corridors "
        "capture outsized ticket revenue: <i>JFK → Outside of NYC</i> (12,990 trips, <b>$100.26</b> avg fare, 19.8 mi), "
        "<i>JFK → Times Sq</i> (9,058 trips, <b>$71.07</b>), and <i>LaGuardia → Times Sq</i> (8,270 trips, <b>$50.38</b>).",
        st["body"],
    ))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 5: DASHBOARD VIEWS & BUSINESS INSIGHTS — PART II (HEATMAP & CONGESTION)
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("SECTION 5 — PAGE 5 OF 6", st["page_tag"]))
    story.append(Paragraph("5. Peak-Hour Flows &amp; Congestion Pricing Fare Economics", st["h1"]))

    story.append(Paragraph(
        "<b>5.1 Temporal Demand Heatmap (Page 2):</b> The 7x24 heatmap tracks Trip Volume, trip-weighted Avg Speed (mph), "
        "and Revenue per Mile across day-of-week and pickup hour. Peak taxi demand concentrates during <b>Saturday evening "
        "18:00–19:00</b> (<b>82,924</b> and <b>81,151</b> trips) and <b>Thursday evening 21:00</b> (<b>76,647</b> trips), "
        "while overnight demand bottoms out between 03:00 and 05:00 before the 07:00–08:00 weekday commute ramp-up.",
        st["body"],
    ))

    fig3_path = ASSETS_DIR / "fig3_peak_heatmap.png"
    story.append(Image(str(fig3_path), width=W_CONTENT, height=55 * mm))
    story.append(Paragraph("Figure 3: 7x24 Peak Demand Heatmap by Day of Week and Pickup Hour across all NYC boroughs.", st["caption"]))

    fig4_path = ASSETS_DIR / "fig4_congestion_impact.png"
    story.append(Image(str(fig4_path), width=W_CONTENT, height=74 * mm))
    story.append(Paragraph("Figure 4: Weighted Average Speed in Congestion vs. Non-Congestion Zones (top) and Hourly CBD Fee Collection (bottom).", st["caption"]))

    story.append(Paragraph("5.2 Congestion Impact &amp; Revenue Component Economics (Page 3)", st["h2"]))
    econ_data = [
        ["Metric / Component", "Observed Value", "Share / Analytical Takeaway"],
        ["Congestion-Charged Trips", "5,652,755 trips (84.9%)", "Weighted avg speed: 10.24 mph; generates $161.97M gross revenue."],
        ["Non-Congestion Trips", "1,004,346 trips (15.1%)", "Weighted avg speed: 14.80 mph (+44.5% faster than congestion zone)."],
        ["Revenue Components ($199.49M)", "Base $141.99M | Tips $17.96M", "NYS Surcharge $10.66M | MTA CBD Fee $3.55M | Tolls $3.45M | Airport $0.72M."],
        ["Payment Mix (6.66M Trips)", "62.8% CC | 28.2% Flex | 8.1% Cash", "Credit Card (4.18M) averages 24.8% tip; Flex Fare (1.88M) reflects e-hail growth."],
    ]
    story.append(styled_table(econ_data, [44 * mm, 46 * mm, 84 * mm], st))

    story.append(PageBreak())

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 6: WHAT-IF DECISION SUPPORT & CONCLUSION
    # ══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("SECTION 6 — PAGE 6 OF 6", st["page_tag"]))
    story.append(Paragraph("6. What-If Decision Support Simulator &amp; Conclusion", st["h1"]))

    story.append(Paragraph(
        "<b>6.1 Policy Simulation Model (Page 4):</b> To assist urban planners and fleet managers in evaluating toll "
        "adjustments, <b>src/metrics.py (simulate_whatif)</b> models monthly trip volume, total taxi revenue, and "
        "municipal congestion fee revenue as a function of three interactive levers: (1) CBD Congestion Fee Adjustment "
        "<b>&#916;f</b> (-$0.75 to +$3.00/trip), (2) Projected Peak-Hour Demand Surge <b>s</b> (-20% to +30%), and "
        "(3) Price Elasticity of Demand <b>&#949;</b> (-0.50 to 0.00). Using the observed baseline MTA CBD fee average of "
        "<b>$0.63</b> per congestion-charged trip and monthly baseline averages (<b>3,328,551 trips/mo</b>, "
        "<b>$99.74M/mo</b> taxi revenue, <b>$7.10M/mo</b> municipal fees):",
        st["body"],
    ))

    story.append(callout_box(
        "<b>Simulation Equations:</b><br/>"
        "&bull; Total Demand Change: <b>&#916;D = s + (&#916;f / f<sub>0</sub>) &times; &#949;</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
        "Simulated Trips: <b>T<sub>sim</sub> = max(0, T<sub>0</sub> &times; (1 + &#916;D))</b><br/>"
        "&bull; Simulated Taxi Revenue: <b>R<sub>sim</sub> = T<sub>sim</sub> &times; (R<sub>0</sub>/T<sub>0</sub> + &#916;f)</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
        "Municipal Fee Revenue: <b>C<sub>sim</sub> = T<sub>sim</sub> &times; (C<sub>0</sub>/T<sub>0</sub> + &#916;f)</b>",
        st, bg=SLATE_100, border=AMBER,
    ))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("6.2 Quantitative Policy Scenario Comparison (Monthly Basis)", st["h2"]))
    sim_data = [
        ["Policy Scenario", "Fee Adj (Δf)", "Surge / Elast.", "Sim. Monthly Trips", "Total Taxi Rev.", "Municipal Fees", "Policy Trade-off"],
        ["1. Status Quo (Baseline)", "$0.00", "0% / -0.30", "3.33M (0.0%)", "$99.74M", "$7.10M", "Reference Jan–Feb 2026 monthly mean."],
        ["2. Mild Toll Hike", "+$0.25", "0% / -0.30", "2.93M (-12.0%)", "$88.55M (-$11.19M)", "$6.99M (-$0.12M)", "High demand sensitivity cuts driver gross."],
        ["3. Peak Demand + Hike", "+$0.50", "+15% / -0.25", "3.16M (-4.9%)", "$96.42M (-$3.33M)", "$8.33M (+$1.23M)", "Surge offsets toll drop; +17.4% municipal yield."],
        ["4. Off-Peak Relief Cut", "-$0.25", "+5% / -0.20", "3.76M (+13.0%)", "$111.74M (+$12.00M)", "$7.08M (-$0.02M)", "Stimulates ridership &amp; fleet revenue at flat fees."],
    ]
    story.append(styled_table(sim_data, [30 * mm, 16 * mm, 21 * mm, 24 * mm, 25 * mm, 22 * mm, 36 * mm], st))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("6.3 Strategic Recommendations for Decision-Makers", st["h2"]))
    recs = [
        "<b>1. Align Congestion Pricing with Peak Elasticity:</b> Static off-peak toll hikes reduce trip volume (-12.0% at +$0.25, &#949;=-0.30) without raising municipal revenue. Raising fees selectively during high-demand surges (+$0.50 with +15% surge) lifts municipal revenue by <b>+$1.23M/mo</b> while preserving 95% of trip volume.",
        "<b>2. Optimize Fleet Dispatch Around Airport &amp; Evening Peaks:</b> Rebalancing idle Manhattan vehicles toward JFK/LaGuardia corridors ($50–$100 avg fares) during midday troughs and back to Midtown/UES for Thursday–Saturday 18:00–22:00 peaks maximizes driver yield per shift.",
        "<b>3. Preserve Out-of-Core Reproducibility:</b> DuckDB processes 7.12M rows in 12.3s into an 853.84 MB Silver CSV and 5 Gold tables under 5 MB total, enabling instant executive cross-filtering without cloud warehouse cost.",
    ]
    for r in recs:
        story.append(Paragraph(r, st["bullet"]))

    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("6.4 Conclusion &amp; Future Integration", st["h2"]))
    story.append(Paragraph(
        "The <b>NYC Urban Mobility &amp; Congestion Pricing Control Tower</b> demonstrates an end-to-end Big Data BI "
        "architecture that converts raw multi-million-row municipal Parquet feeds into validated Star-Schema tables, "
        "interactive Plotly analytics, and publication-ready visual assets. As a next phase, linking real-time roadway "
        "density estimates (such as YOLOv8s + LWR PDE traffic state predictions) directly into the Congestion Pricing "
        "simulator will enable dynamic, congestion-responsive tolling recommendations in real time.",
        st["body"],
    ))
    story.append(Spacer(1, 3 * mm))

    story.append(callout_box(
        "<b>Reproducibility Commands:</b> &nbsp; "
        "1) <i>python src/etl_pipeline.py</i> &nbsp;&rarr;&nbsp; "
        "2) <i>pytest tests/ -v</i> (36 passed) &nbsp;&rarr;&nbsp; "
        "3) <i>python src/report_exporter.py</i> &nbsp;&rarr;&nbsp; "
        "4) <i>streamlit run app.py</i>",
        st, bg=AMBER_SOFT, border=AMBER_DARK,
    ))

    doc.build(story, onFirstPage=draw_header_footer, onLaterPages=draw_header_footer)
    print(f"PDF generated -> {OUT_PDF}")


if __name__ == "__main__":
    generate_pdf()
