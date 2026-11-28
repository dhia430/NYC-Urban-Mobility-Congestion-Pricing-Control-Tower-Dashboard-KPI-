"""
app.py — NYC Urban Mobility & Congestion Pricing Control Tower
Multi-page interactive Streamlit + Plotly dashboard
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# ── Paths & Local Imports ───────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.metrics import compute_kpis, compute_mom_delta, simulate_whatif, weighted_avg

GOLD_DIR = ROOT / "data" / "gold"
AUDIT_JSON = GOLD_DIR / "etl_audit.json"

# ── Design system ───────────────────────────────────────────────────────────────
AMBER = "#F59E0B"
SLATE_900 = "#0F172A"
SLATE_800 = "#1E293B"
SLATE_700 = "#334155"
SLATE_400 = "#94A3B8"
SLATE_200 = "#CBD5E1"
CYAN = "#06B6D4"
ROSE = "#F43F5E"
VIOLET = "#8B5CF6"
GREEN = "#10B981"
BLUE = "#3B82F6"

BOROUGH_COLORS = {
    "Manhattan": AMBER,
    "Queens": CYAN,
    "Brooklyn": VIOLET,
    "Bronx": GREEN,
    "Staten Island": ROSE,
    "EWR": "#64748B",
    "Unknown": "#475569",
}

FLOW_COLORS = {
    "Airport Flow (JFK/LGA/EWR)": CYAN,
    "Midtown Core Flow": AMBER,
    "Other Urban Flow": VIOLET,
}

DAY_NAMES = {0: "Sun", 1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat"}

# ── Page config ─────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NYC Mobility Control Tower",
    page_icon="🚕",
    layout="wide",
    initial_sidebar_state="expanded",
)


def get_theme_palette(theme_mode: str) -> dict:
    """Return consistent color tokens for Dark Slate or Light Executive theme."""
    if theme_mode == "Light Executive":
        return {
            "mode": "light",
            "plotly_template": "plotly_white",
            "bg": "#F1F5F9",
            "header_bg": "rgba(248, 250, 252, 0.95)",
            "card": "#FFFFFF",
            "card_end": "#F8FAFC",
            "sidebar_top": "#FFFFFF",
            "sidebar_bot": "#F1F5F9",
            "input_bg": "#FFFFFF",
            "input_text": "#0F172A",
            "border": "#CBD5E1",
            "text": "#0F172A",
            "muted": "#475569",
            "plot_bg": "#FFFFFF",
            "paper_bg": "#FFFFFF",
            "grid": "#E2E8F0",
            "bar_baseline": "#94A3B8",
            "tab_bg": "#E2E8F0",
            "axis_amber": "#B45309",
            "axis_cyan": "#0E7490",
        }
    return {
        "mode": "dark",
        "plotly_template": "plotly_dark",
        "bg": SLATE_900,
        "header_bg": "rgba(15, 23, 42, 0.95)",
        "card": SLATE_800,
        "card_end": SLATE_900,
        "sidebar_top": SLATE_800,
        "sidebar_bot": SLATE_900,
        "input_bg": SLATE_900,
        "input_text": "#F1F5F9",
        "border": SLATE_700,
        "text": "#F1F5F9",
        "muted": SLATE_400,
        "plot_bg": SLATE_900,
        "paper_bg": SLATE_800,
        "grid": SLATE_700,
        "bar_baseline": SLATE_700,
        "tab_bg": SLATE_800,
        "axis_amber": AMBER,
        "axis_cyan": CYAN,
    }


def inject_css(pal: dict):
    is_light = pal["mode"] == "light"
    tag_bg = "#F59E0B" if is_light else "#EF4444"
    tag_text = "#0F172A" if is_light else "#FFFFFF"
    st.markdown(f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

      html, body, .stApp {{
        font-family: 'Inter', sans-serif !important;
        background-color: {pal['bg']} !important;
        color: {pal['text']} !important;
      }}

      /* Top Streamlit header bar */
      header[data-testid="stHeader"] {{
        background-color: {pal['header_bg']} !important;
        border-bottom: 1px solid {pal['border']};
        backdrop-filter: blur(8px);
      }}
      header[data-testid="stHeader"] * {{
        color: {pal['text']} !important;
      }}

      .main, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        background-color: {pal['bg']} !important;
        color: {pal['text']} !important;
      }}

      /* Give generous top padding so header bar never clips tabs or title */
      .block-container {{
        padding-top: 3.6rem !important;
        padding-bottom: 2.5rem !important;
      }}

      /* Sidebar */
      section[data-testid="stSidebar"] {{
        background: linear-gradient(180deg, {pal['sidebar_top']} 0%, {pal['sidebar_bot']} 100%) !important;
        border-right: 1px solid {pal['border']};
      }}
      section[data-testid="stSidebar"] p,
      section[data-testid="stSidebar"] span,
      section[data-testid="stSidebar"] label,
      section[data-testid="stSidebar"] div[data-testid="stMarkdownContainer"] {{
        color: {pal['text']} !important;
      }}

      /* Sidebar & main inputs (DateInput, Selectbox, Multiselect, Popovers) */
      [data-baseweb="input"],
      [data-baseweb="input"] > div,
      [data-baseweb="base-input"],
      [data-baseweb="select"] > div,
      [data-baseweb="select"] > div > div,
      [data-testid="stDateInput"] > div > div {{
        background-color: {pal['input_bg']} !important;
        border-color: {pal['border']} !important;
        color: {pal['input_text']} !important;
      }}
      [data-baseweb="input"] input,
      [data-baseweb="select"] input,
      [data-baseweb="select"] span,
      [data-baseweb="select"] svg {{
        color: {pal['input_text']} !important;
        fill: {pal['muted']} !important;
      }}
      [data-baseweb="popover"],
      [data-baseweb="popover"] ul,
      [data-baseweb="menu"] {{
        background-color: {pal['card']} !important;
        color: {pal['text']} !important;
        border-color: {pal['border']} !important;
      }}
      [data-baseweb="menu"] li:hover {{
        background-color: {pal['tab_bg']} !important;
      }}
      [data-baseweb="tag"] {{
        background-color: {tag_bg} !important;
        color: {tag_text} !important;
      }}
      [data-baseweb="tag"] span, [data-baseweb="tag"] svg {{
        color: {tag_text} !important;
        fill: {tag_text} !important;
      }}
      .sidebar-brand-title {{
        font-size: 1.15rem;
        font-weight: 700;
        color: {'#D97706' if is_light else '#F59E0B'} !important;
      }}
      .sidebar-brand-sub {{
        font-size: 0.76rem;
        color: {pal['muted']} !important;
      }}

      /* Widget labels & captions */
      [data-testid="stWidgetLabel"] p,
      [data-testid="stWidgetLabel"] label,
      [data-testid="stRadio"] label p,
      [data-testid="stCaptionContainer"] p {{
        color: {pal['text']} !important;
      }}

      /* Expander & surface borders */
      [data-testid="stExpander"] {{
        background-color: {pal['card']} !important;
        border: 1px solid {pal['border']} !important;
        border-radius: 12px !important;
      }}
      [data-testid="stExpander"] summary,
      [data-testid="stExpander"] summary * {{
        color: {pal['text']} !important;
      }}

      /* Tabs */
      .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
        background: {pal['tab_bg']};
        border: 1px solid {pal['border']};
        border-radius: 12px;
        padding: 6px;
        margin-bottom: 0.75rem;
      }}
      .stTabs [data-baseweb="tab"] {{
        background: transparent;
        border-radius: 8px;
        color: {pal['muted']} !important;
        font-weight: 600;
        padding: 9px 20px;
        transition: all 0.2s;
      }}
      .stTabs [aria-selected="true"] {{
        background: linear-gradient(135deg, #F59E0B, #D97706) !important;
        color: #0F172A !important;
        font-weight: 700 !important;
        box-shadow: 0 2px 8px rgba(245, 158, 11, 0.28);
      }}

      /* Hero banner */
      .hero-banner {{
        background: linear-gradient(135deg, {pal['card']} 0%, {pal['card_end']} 100%);
        border: 1px solid {pal['border']};
        border-left: 4px solid #F59E0B;
        border-radius: 14px;
        padding: 14px 20px;
        margin-bottom: 16px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        box-shadow: 0 2px 10px rgba(15, 23, 42, {0.05 if is_light else 0.25});
      }}
      .hero-title {{
        font-size: 1.25rem;
        font-weight: 700;
        color: {pal['text']};
        margin: 0;
      }}
      .hero-sub {{
        font-size: 0.82rem;
        color: {pal['muted']};
        margin-top: 2px;
      }}

      /* KPI Cards — uniform height & alignment */
      .kpi-card {{
        background: linear-gradient(135deg, {pal['card']} 0%, {pal['card_end']} 100%);
        border: 1px solid {pal['border']};
        border-radius: 16px;
        padding: 18px 16px;
        min-height: 124px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        text-align: center;
        transition: transform 0.2s, border-color 0.2s;
        position: relative;
        overflow: hidden;
        box-shadow: 0 2px 10px rgba(15, 23, 42, {0.06 if is_light else 0.25});
      }}
      .kpi-card:hover {{
        transform: translateY(-3px);
        border-color: #F59E0B;
      }}
      .kpi-card::before {{
        content: '';
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 4px;
        border-radius: 16px 16px 0 0;
      }}
      .kpi-amber::before {{ background: linear-gradient(90deg, #F59E0B, #EF4444); }}
      .kpi-cyan::before {{ background: linear-gradient(90deg, #06B6D4, #3B82F6); }}
      .kpi-violet::before {{ background: linear-gradient(90deg, #8B5CF6, #EC4899); }}
      .kpi-green::before {{ background: linear-gradient(90deg, #10B981, #06B6D4); }}
      .kpi-rose::before {{ background: linear-gradient(90deg, #F43F5E, #F59E0B); }}

      .kpi-label {{ font-size: 0.72rem; color: {pal['muted']}; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 6px; }}
      .kpi-value {{ font-size: 1.65rem; font-weight: 700; color: {pal['text']}; line-height: 1.15; white-space: nowrap; }}
      .kpi-delta-pos {{ font-size: 0.78rem; color: #059669; font-weight: 600; margin-top: 6px; }}
      .kpi-delta-neg {{ font-size: 0.78rem; color: #E11D48; font-weight: 600; margin-top: 6px; }}
      .kpi-delta-neu {{ font-size: 0.78rem; color: {pal['muted']}; font-weight: 600; margin-top: 6px; }}

      .section-title {{
        font-size: 1.08rem;
        font-weight: 700;
        color: {pal['text']};
        padding: 6px 0;
        border-bottom: 2px solid #F59E0B;
        margin-bottom: 14px;
        display: inline-block;
      }}

      .stDownloadButton > button {{
        background: linear-gradient(135deg, #F59E0B, #D97706);
        color: #0F172A;
        border: none;
        border-radius: 10px;
        font-weight: 700;
        padding: 10px 24px;
        transition: opacity 0.2s;
      }}
      .stDownloadButton > button:hover {{ opacity: 0.88; }}

      [data-testid="stMetricValue"] {{ color: {pal['text']} !important; }}
      [data-testid="stMetricLabel"] {{ color: {pal['muted']} !important; }}
    </style>
    """, unsafe_allow_html=True)


# ── Data loading ────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner="Loading dashboard data...")
def load_all_gold():
    data = {}
    files = {
        "daily": "gold_daily_kpis.csv",
        "heatmap": "gold_hourly_heatmap.csv",
        "zones": "gold_zone_performance.csv",
        "corridors": "gold_top_corridors.csv",
        "congestion": "gold_congestion_impact.csv",
    }
    for key, fname in files.items():
        path = GOLD_DIR / fname
        if path.exists():
            df = pd.read_csv(path)
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"])
            data[key] = df
        else:
            data[key] = pd.DataFrame()
    return data


@st.cache_data
def load_audit():
    if AUDIT_JSON.exists():
        with open(AUDIT_JSON) as f:
            return json.load(f)
    return {}


def etl_not_run_warning():
    st.error("⚠️ Gold data not found. Please run the ETL pipeline first.")
    st.code("python src/etl_pipeline.py", language="bash")
    st.info("After running ETL, refresh this page.")
    st.stop()


# ── Helper functions ────────────────────────────────────────────────────────────
def fmt_number(n):
    if abs(n) >= 1_000_000:
        return f"{n/1_000_000:.2f}M"
    if abs(n) >= 1_000:
        return f"{n/1_000:.1f}K"
    return f"{n:,.0f}"


def fmt_currency(n):
    if abs(n) >= 1_000_000:
        return f"${n/1_000_000:.2f}M"
    if abs(n) >= 1_000:
        return f"${n/1_000:.1f}K"
    return f"${n:,.0f}"


def delta_html(val, unit="", inverse=False):
    if val is None:
        return '<div class="kpi-delta-neu">— Single Period</div>'
    positive = val > 0
    if inverse:
        positive = not positive
    cls = "kpi-delta-pos" if positive else ("kpi-delta-neg" if val < 0 else "kpi-delta-neu")
    arrow = "▲" if val > 0 else ("▼" if val < 0 else "●")
    return f'<div class="{cls}">{arrow} {abs(val):.1f}%{unit} MoM</div>'


def kpi_card(label, value, delta_val=None, color_cls="kpi-amber", icon=""):
    delta_str = delta_html(delta_val)
    return f"""
    <div class="kpi-card {color_cls}">
      <div class="kpi-label">{icon} {label}</div>
      <div class="kpi-value">{value}</div>
      {delta_str}
    </div>"""


def apply_filters(df, date_range, boroughs, payment_types, cong_toggle):
    if df.empty:
        return df
    if "date" in df.columns:
        df = df[(df["date"] >= pd.Timestamp(date_range[0])) & (df["date"] <= pd.Timestamp(date_range[1]))]
    if boroughs and "pu_borough" in df.columns:
        df = df[df["pu_borough"].isin(boroughs)]
    if payment_types and "payment_label" in df.columns:
        df = df[df["payment_label"].isin(payment_types)]
    if cong_toggle == "Congestion-Charged Only" and "is_congestion_zone" in df.columns:
        df = df[df["is_congestion_zone"] == 1]
    elif cong_toggle == "Non-Congestion" and "is_congestion_zone" in df.columns:
        df = df[df["is_congestion_zone"] == 0]
    return df


def plotly_theme_layout(fig, pal, title="", height=380):
    fig.update_layout(
        template=pal["plotly_template"],
        title=dict(text=title, font=dict(size=14, color=pal["text"], family="Inter"), x=0),
        paper_bgcolor=pal["paper_bg"],
        plot_bgcolor=pal["plot_bg"],
        font=dict(family="Inter", color=pal["text"]),
        height=height,
        margin=dict(l=16, r=16, t=48, b=16),
        legend=dict(bgcolor=pal["paper_bg"], bordercolor=pal["border"], borderwidth=1, font=dict(color=pal["text"])),
        xaxis=dict(gridcolor=pal["grid"], linecolor=pal["border"], tickfont=dict(color=pal["muted"]), title_font=dict(color=pal["text"])),
        yaxis=dict(gridcolor=pal["grid"], linecolor=pal["border"], tickfont=dict(color=pal["muted"]), title_font=dict(color=pal["text"])),
        hoverlabel=dict(bgcolor=pal["card"], bordercolor=pal["border"], font=dict(color=pal["text"])),
    )
    if fig.layout.annotations:
        for ann in fig.layout.annotations:
            ann.font.color = pal["text"]
    return fig


def download_button(df, label="Download Filtered Gold Data (CSV)", filename="data.csv", key=None):
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"⬇️ {label}",
        data=csv,
        file_name=filename,
        mime="text/csv",
        use_container_width=True,
        key=key,
    )


def classify_corridor(pu_zone: str, do_zone: str) -> str:
    """Tag OD corridors by Airport (JFK/LGA/EWR) vs Midtown Core vs Other Urban Flow."""
    pair = f"{pu_zone} {do_zone}".lower()
    if any(k in pair for k in ("jfk", "laguardia", "newark")):
        return "Airport Flow (JFK/LGA/EWR)"
    if any(k in pair for k in ("midtown", "times sq", "penn station", "grand central", "garment", "murray hill")):
        return "Midtown Core Flow"
    return "Other Urban Flow"


# ── Load data ───────────────────────────────────────────────────────────────────
data = load_all_gold()
audit = load_audit()

if data["daily"].empty:
    etl_not_run_warning()

df_daily_all = data["daily"]
df_heatmap_all = data["heatmap"]
df_zones_all = data["zones"]
df_corridors_all = data["corridors"]
df_cong_all = data["congestion"]

# ── Sidebar ─────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="text-align:center; padding: 12px 0 12px 0;">
      <div style="font-size:2.2rem;">🚕</div>
      <div class="sidebar-brand-title">NYC Control Tower</div>
      <div class="sidebar-brand-sub">Urban Mobility &amp; Congestion Analytics</div>
    </div>
    """, unsafe_allow_html=True)

    theme_mode = st.radio(
        "🎨 Executive Theme",
        ["Dark Slate", "Light Executive"],
        horizontal=True,
    )
    pal = get_theme_palette(theme_mode)
    inject_css(pal)

    st.divider()
    st.markdown("**🗓 Date Range**")
    min_date = df_daily_all["date"].min().date()
    max_date = df_daily_all["date"].max().date()
    date_range = st.date_input(
        "Select period",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        label_visibility="collapsed",
    )
    if isinstance(date_range, tuple) and len(date_range) == 2:
        d_start, d_end = date_range
    else:
        d_start, d_end = min_date, max_date

    st.markdown("**🗺 Pickup Borough**")
    all_boroughs = sorted(df_daily_all["pu_borough"].dropna().unique().tolist())
    boroughs = st.multiselect("Boroughs", all_boroughs, default=all_boroughs, label_visibility="collapsed")
    if not boroughs:
        boroughs = all_boroughs

    st.markdown("**💳 Payment Type**")
    all_payments = sorted(df_daily_all["payment_label"].dropna().unique().tolist()) if "payment_label" in df_daily_all.columns else []
    payments = st.multiselect("Payment", all_payments, default=all_payments, label_visibility="collapsed")
    if not payments:
        payments = all_payments

    st.markdown("**🚦 Congestion Zone**")
    cong_toggle = st.radio(
        "Congestion",
        ["All Trips", "Congestion-Charged Only", "Non-Congestion"],
        label_visibility="collapsed",
    )

    st.divider()
    if audit:
        clean = audit.get("clean_row_count", 0)
        st.markdown(f"""
        <div style="font-size:0.74rem; color:{pal['muted']}; line-height:1.6;">
        📊 <b style="color:{pal['text']};">{clean:,}</b> clean trips<br>
        📁 <b style="color:{pal['text']};">{audit.get('silver_csv_size_mb', 0):.1f} MB</b> silver CSV<br>
        ⏱ ETL: <b style="color:{pal['text']};">{audit.get('etl_runtime_seconds', 0):.1f}s</b><br>
        📅 <b style="color:{pal['text']};">{audit.get('data_date_range', {}).get('min','?')}</b> → <b style="color:{pal['text']};">{audit.get('data_date_range', {}).get('max','?')}</b>
        </div>
        """, unsafe_allow_html=True)

# ── Apply filters ───────────────────────────────────────────────────────────────
filter_args = ((d_start, d_end), boroughs, payments, cong_toggle)
df_daily = apply_filters(df_daily_all.copy(), *filter_args)
df_heatmap = apply_filters(df_heatmap_all.copy(), *filter_args)
df_zones = apply_filters(df_zones_all.copy(), *filter_args)
df_corridors = apply_filters(df_corridors_all.copy(), *filter_args)
df_cong = apply_filters(df_cong_all.copy(), *filter_args)

# When Congestion Zone toggle is active, cross-filter Page 1 KPIs & trends via df_cong
if cong_toggle == "All Trips":
    df_overview = df_daily
else:
    if not df_cong.empty:
        df_overview = df_cong.copy()
        df_overview["total_congestion_fees"] = (
            df_overview["total_cbd_fee"].fillna(0) + df_overview["total_cong_surcharge"].fillna(0)
        )
    else:
        df_overview = pd.DataFrame()

kpis = compute_kpis(df_overview)
mom = compute_mom_delta(df_overview)

# Reference full revenue_per_mile from df_daily if Congestion Zone toggle uses df_cong (which lacks distance)
if cong_toggle != "All Trips" and kpis["revenue_per_mile"] == 0:
    rpm_display = "N/A"
    rpm_sub_override = '<div class="kpi-delta-neu">All Trips filter only</div>'
else:
    rpm_display = f"${kpis['revenue_per_mile']:.2f}"
    rpm_sub_override = None

# ── Top Control Tower Banner ────────────────────────────────────────────────────
st.markdown(f"""
<div class="hero-banner">
  <div>
    <div class="hero-title">🚕 NYC Urban Mobility &amp; Congestion Pricing Control Tower</div>
    <div class="hero-sub">Window: <b>{d_start}</b> → <b>{d_end}</b> &nbsp;|&nbsp; Boroughs: <b>{len(boroughs)}/{len(all_boroughs)}</b> &nbsp;|&nbsp; Congestion Filter: <b>{cong_toggle}</b></div>
  </div>
  <div style="font-size:0.78rem; color:{pal['muted']}; text-align:right;">
    Mode: <b style="color:#F59E0B;">{theme_mode}</b>
  </div>
</div>
""", unsafe_allow_html=True)

# ── Tabs ─────────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Executive Overview",
    "🗺 Urban Demand & Flows",
    "⚡ Congestion Pricing",
    "🔮 What-If Simulator",
])

# ══════════════════════════════════════════════════════════════════════════════
# PAGE 1: EXECUTIVE OVERVIEW & REVENUE PULSE
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown('<div class="section-title">Executive Overview — Revenue Pulse</div>', unsafe_allow_html=True)

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.markdown(kpi_card("Total Valid Trips", fmt_number(kpis["total_trips"]), mom.get("total_trips_delta"), "kpi-amber", "🚖"), unsafe_allow_html=True)
    with c2:
        st.markdown(kpi_card("Gross Revenue", fmt_currency(kpis["gross_revenue"]), mom.get("gross_revenue_delta"), "kpi-cyan", "💰"), unsafe_allow_html=True)
    with c3:
        if rpm_sub_override:
            st.markdown(f"""
            <div class="kpi-card kpi-violet">
              <div class="kpi-label">📍 Revenue / Mile</div>
              <div class="kpi-value">{rpm_display}</div>
              {rpm_sub_override}
            </div>""", unsafe_allow_html=True)
        else:
            st.markdown(kpi_card("Revenue / Mile", rpm_display, mom.get("revenue_per_mile_delta"), "kpi-violet", "📍"), unsafe_allow_html=True)
    with c4:
        st.markdown(kpi_card("Avg CC Tip", f"{kpis['avg_tip_pct']:.1f}%", mom.get("avg_tip_pct_delta"), "kpi-green", "💳"), unsafe_allow_html=True)
    with c5:
        st.markdown(kpi_card("Congestion Fees", fmt_currency(kpis["total_congestion_fees"]), mom.get("total_congestion_fees_delta"), "kpi-rose", "🚦"), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Visual 1: Dual-axis Daily Trend
    if not df_overview.empty:
        daily_agg = df_overview.groupby("date").agg(
            trip_count=("trip_count", "sum"),
            gross_revenue=("gross_revenue", "sum"),
        ).reset_index().sort_values("date")

        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Bar(
            x=daily_agg["date"], y=daily_agg["trip_count"],
            name="Trip Volume", marker_color=AMBER, opacity=0.82,
        ), secondary_y=False)
        fig.add_trace(go.Scatter(
            x=daily_agg["date"], y=daily_agg["gross_revenue"],
            name="Gross Revenue ($)", line=dict(color=pal["axis_cyan"], width=2.5),
            mode="lines+markers", marker=dict(size=5),
        ), secondary_y=True)
        fig.update_yaxes(
            title_text="Trip Volume",
            title_font=dict(color=pal["axis_amber"], size=12),
            tickfont=dict(color=pal["axis_amber"]),
            gridcolor=pal["grid"],
            secondary_y=False,
        )
        fig.update_yaxes(
            title_text="Gross Revenue ($)",
            title_font=dict(color=pal["axis_cyan"], size=12),
            tickfont=dict(color=pal["axis_cyan"]),
            gridcolor=pal["grid"],
            secondary_y=True,
        )
        plotly_theme_layout(fig, pal, "📈 Daily Trip Volume & Revenue Trend", height=360)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No records match the current sidebar filters.")

    col_a, col_b = st.columns([3, 2])

    # Visual 2: Revenue & Trip Share by Borough (horizontal bar with $/mi annotation + donut)
    with col_a:
        if not df_overview.empty:
            bor_df = df_overview.copy()
            has_dist = "avg_distance" in bor_df.columns
            if has_dist:
                bor_df["total_distance"] = bor_df["avg_distance"] * bor_df["trip_count"]
            else:
                bor_df["total_distance"] = 0.0

            bor_agg = bor_df.groupby("pu_borough").agg(
                trip_count=("trip_count", "sum"),
                gross_revenue=("gross_revenue", "sum"),
                total_distance=("total_distance", "sum"),
            ).reset_index()
            total_rev_all = bor_agg["gross_revenue"].sum()
            bor_agg["revenue_per_mile"] = np.where(
                bor_agg["total_distance"] > 0,
                bor_agg["gross_revenue"] / bor_agg["total_distance"],
                np.nan,
            )
            bor_agg["rev_share_pct"] = bor_agg["gross_revenue"] / total_rev_all * 100 if total_rev_all > 0 else 0
            bor_agg = bor_agg.sort_values("gross_revenue", ascending=True)
            colors = [BOROUGH_COLORS.get(b, AMBER) for b in bor_agg["pu_borough"]]

            labels_txt = []
            for v, rpm in zip(bor_agg["gross_revenue"], bor_agg["revenue_per_mile"]):
                if pd.notna(rpm):
                    labels_txt.append(f"${v/1e6:.1f}M (${rpm:.2f}/mi)" if v >= 1e6 else f"${v:,.0f} (${rpm:.2f}/mi)")
                else:
                    labels_txt.append(f"${v/1e6:.1f}M" if v >= 1e6 else f"${v:,.0f}")

            max_rev = max(bor_agg["gross_revenue"].max(), 1.0)
            fig2 = go.Figure(go.Bar(
                y=bor_agg["pu_borough"],
                x=bor_agg["gross_revenue"],
                orientation="h",
                marker_color=colors,
                text=labels_txt,
                textposition="outside",
                textfont=dict(color=pal["text"], size=10),
                customdata=np.stack([bor_agg["trip_count"], bor_agg["rev_share_pct"]], axis=-1),
                hovertemplate="<b>%{y}</b><br>Revenue: $%{x:,.0f} (%{customdata[1]:.1f}%)<br>Trips: %{customdata[0]:,.0f}<extra></extra>",
            ))
            plotly_theme_layout(fig2, pal, "🗺 Gross Revenue by Borough (with $/mi)", height=340)
            fig2.update_xaxes(range=[0, max_rev * 1.32])
            st.plotly_chart(fig2, use_container_width=True)

    with col_b:
        if not df_overview.empty:
            bor_trips = df_overview.groupby("pu_borough")["trip_count"].sum().reset_index()
            colors_pie = [BOROUGH_COLORS.get(b, AMBER) for b in bor_trips["pu_borough"]]
            fig3 = go.Figure(go.Pie(
                labels=bor_trips["pu_borough"],
                values=bor_trips["trip_count"],
                marker=dict(colors=colors_pie),
                textinfo="label+percent",
                textfont=dict(size=10, color=pal["text"]),
                hole=0.48,
            ))
            plotly_theme_layout(fig3, pal, "🗺 Trip Share by Borough", height=340)
            st.plotly_chart(fig3, use_container_width=True)

    # Visual 3: ETL Data Quality Summary expander
    with st.expander("🔍 ETL Data Quality Summary", expanded=False):
        if audit:
            a1, a2, a3, a4 = st.columns(4)
            a1.metric("Raw Rows", f"{audit.get('raw_row_count', 0):,}")
            a2.metric("Clean Rows", f"{audit.get('clean_row_count', 0):,}")
            a3.metric("Drop Rate", f"{audit.get('drop_rate_pct', 0):.2f}%")
            a4.metric("Silver CSV", f"{audit.get('silver_csv_size_mb', 0):.1f} MB")
            st.json(audit)
        else:
            st.warning("No ETL audit data found. Run the ETL pipeline first.")

    st.divider()
    download_button(df_overview, "Download Filtered Gold Data (CSV)", "gold_daily_kpis_filtered.csv", key="dl_p1")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2: URBAN DEMAND & PEAK-HOUR FLOWS
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
    st.markdown('<div class="section-title">Urban Demand & Peak-Hour Flows</div>', unsafe_allow_html=True)

    # Visual 1: 7×24 Heatmap (weighted average for rate metrics)
    heatmap_metric = st.selectbox(
        "🌡 Heatmap Metric",
        ["Trip Volume", "Avg Speed (mph)", "Revenue per Mile"],
        key="heatmap_metric",
    )

    metric_col_map = {
        "Trip Volume": "trip_count",
        "Avg Speed (mph)": "avg_speed_mph",
        "Revenue per Mile": "avg_revenue_per_mile",
    }
    mc = metric_col_map[heatmap_metric]

    if not df_heatmap.empty and mc in df_heatmap.columns:
        hm = df_heatmap.copy()
        if mc == "trip_count":
            agg_hm = hm.groupby(["day_of_week", "pickup_hour"])["trip_count"].sum().reset_index(name="val")
        else:
            hm["weighted_val"] = hm[mc] * hm["trip_count"]
            agg_hm = hm.groupby(["day_of_week", "pickup_hour"]).agg(
                weighted_val=("weighted_val", "sum"),
                trip_count=("trip_count", "sum"),
            ).reset_index()
            agg_hm["val"] = agg_hm["weighted_val"] / agg_hm["trip_count"].replace(0, np.nan)

        pivot = agg_hm.pivot(index="day_of_week", columns="pickup_hour", values="val").fillna(0)
        pivot = pivot.reindex(sorted(pivot.index))
        pivot.index = [DAY_NAMES.get(i, str(i)) for i in pivot.index]

        colorscale = "YlOrRd" if mc != "avg_speed_mph" else "RdYlGn"
        fmt_hover = ":,.0f" if mc == "trip_count" else ":,.2f"
        fig_hm = go.Figure(go.Heatmap(
            z=pivot.values,
            x=[f"{int(h):02d}:00" for h in pivot.columns],
            y=list(pivot.index),
            colorscale=colorscale,
            colorbar=dict(title=dict(text=heatmap_metric, font=dict(color=pal["text"])), tickfont=dict(color=pal["muted"])),
            hovertemplate="<b>%{y}</b> at <b>%{x}</b><br>" + heatmap_metric + ": %{z" + fmt_hover + "}<extra></extra>",
        ))
        plotly_theme_layout(fig_hm, pal, f"🌡 {heatmap_metric} by Day of Week × Pickup Hour", height=320)
        st.plotly_chart(fig_hm, use_container_width=True)
    else:
        st.warning("Heatmap data not available for current filters.")

    col2a, col2b = st.columns([3, 2])

    # Visual 2: Top 15 Origin-Destination Corridors (Bar or Sankey, Airport vs Midtown highlighted)
    with col2a:
        corr_style = st.radio(
            "🛣 Corridor Visualization",
            ["Horizontal Bar", "Sankey Flow Diagram"],
            horizontal=True,
            key="corr_style",
        )
        if not df_corridors.empty:
            top_corr = df_corridors.nlargest(15, "trip_count").copy()
            top_corr["corridor"] = top_corr["pu_zone"].fillna("?") + " → " + top_corr["do_zone"].fillna("?")
            top_corr["flow_type"] = [
                classify_corridor(pu, do) for pu, do in zip(top_corr["pu_zone"].fillna(""), top_corr["do_zone"].fillna(""))
            ]

            if corr_style == "Horizontal Bar":
                top_corr_plot = top_corr.sort_values("trip_count", ascending=True)
                fig_corr = go.Figure()
                for flow_type, grp in top_corr_plot.groupby("flow_type", sort=False):
                    fig_corr.add_trace(go.Bar(
                        y=grp["corridor"],
                        x=grp["trip_count"],
                        orientation="h",
                        name=flow_type,
                        marker_color=FLOW_COLORS.get(flow_type, VIOLET),
                        text=[f"{v:,}" for v in grp["trip_count"]],
                        textposition="outside",
                        textfont=dict(color=pal["text"], size=9),
                        customdata=grp["avg_fare"],
                        hovertemplate="<b>%{y}</b><br>Type: " + flow_type + "<br>Trips: %{x:,}<br>Avg Fare: $%{customdata:.2f}<extra></extra>",
                    ))
                max_trips_corr = max(top_corr_plot["trip_count"].max(), 1)
                plotly_theme_layout(fig_corr, pal, "🛣 Top 15 OD Corridors (Airport vs. Midtown Highlighted)", height=450)
                fig_corr.update_layout(barmode="stack", yaxis=dict(categoryorder="total ascending"))
                fig_corr.update_xaxes(range=[0, max_trips_corr * 1.18])
                st.plotly_chart(fig_corr, use_container_width=True)
            else:
                pu_nodes = [f"PU: {z}" for z in top_corr["pu_zone"].unique()]
                do_nodes = [f"DO: {z}" for z in top_corr["do_zone"].unique()]
                all_nodes = pu_nodes + do_nodes
                node_idx = {name: idx for idx, name in enumerate(all_nodes)}
                link_colors = [
                    "rgba(6,182,212,0.55)" if ft == "Airport Flow (JFK/LGA/EWR)"
                    else ("rgba(245,158,11,0.55)" if ft == "Midtown Core Flow" else "rgba(139,92,246,0.45)")
                    for ft in top_corr["flow_type"]
                ]
                fig_sankey = go.Figure(go.Sankey(
                    node=dict(
                        pad=14,
                        thickness=18,
                        line=dict(color=pal["border"], width=0.5),
                        label=all_nodes,
                        color=[AMBER if n.startswith("PU:") else CYAN for n in all_nodes],
                    ),
                    link=dict(
                        source=[node_idx[f"PU: {z}"] for z in top_corr["pu_zone"]],
                        target=[node_idx[f"DO: {z}"] for z in top_corr["do_zone"]],
                        value=top_corr["trip_count"].tolist(),
                        color=link_colors,
                    ),
                ))
                plotly_theme_layout(fig_sankey, pal, "🛣 Top 15 OD Flows (Amber: Midtown, Cyan: Airport)", height=450)
                st.plotly_chart(fig_sankey, use_container_width=True)
        else:
            st.info("No corridor records match the selected boroughs.")

    # Visual 3: Top Pickup Zones table (weighted averages + search before top-N + numeric sort)
    with col2b:
        st.markdown('<div class="section-title" style="font-size:0.95rem;">🏙 Top Pickup Zones</div>', unsafe_allow_html=True)
        if not df_zones.empty:
            z = df_zones.copy()
            z["w_fare"] = z["avg_fare"] * z["trip_count"]
            z["w_speed"] = z["avg_speed_mph"] * z["trip_count"]
            z["w_cong"] = z["congestion_share_pct"] * z["trip_count"]

            zone_agg = z.groupby(["pu_borough", "pu_zone"]).agg(
                trip_count=("trip_count", "sum"),
                w_fare=("w_fare", "sum"),
                w_speed=("w_speed", "sum"),
                w_cong=("w_cong", "sum"),
            ).reset_index()
            zone_agg["Avg Fare ($)"] = zone_agg["w_fare"] / zone_agg["trip_count"].replace(0, np.nan)
            zone_agg["Avg Speed (mph)"] = zone_agg["w_speed"] / zone_agg["trip_count"].replace(0, np.nan)
            zone_agg["Congestion (%)"] = zone_agg["w_cong"] / zone_agg["trip_count"].replace(0, np.nan)

            search = st.text_input("🔍 Search zone", "", key="zone_search")
            if search:
                zone_agg = zone_agg[zone_agg["pu_zone"].str.contains(search, case=False, na=False)]

            zone_display = zone_agg.nlargest(50, "trip_count")[
                ["pu_borough", "pu_zone", "trip_count", "Avg Fare ($)", "Avg Speed (mph)", "Congestion (%)"]
            ].rename(columns={"pu_borough": "Borough", "pu_zone": "Zone", "trip_count": "Trips"})

            st.dataframe(
                zone_display,
                hide_index=True,
                height=405,
                use_container_width=True,
                column_config={
                    "Trips": st.column_config.NumberColumn(format="%d"),
                    "Avg Fare ($)": st.column_config.NumberColumn(format="$%.2f"),
                    "Avg Speed (mph)": st.column_config.NumberColumn(format="%.1f"),
                    "Congestion (%)": st.column_config.NumberColumn(format="%.1f%%"),
                },
            )

    st.divider()
    download_button(df_corridors, "Download Filtered Gold Data (CSV)", "gold_corridors_filtered.csv", key="dl_p2")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 3: CONGESTION PRICING & FARE ECONOMICS
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
    st.markdown('<div class="section-title">Congestion Pricing & Fare Economics</div>', unsafe_allow_html=True)

    # Visual 1: Stacked Bar / Area — Revenue components
    if not df_daily.empty:
        rev_style = st.radio(
            "💰 Revenue Breakdown Chart Type",
            ["Stacked Bar", "Stacked Area"],
            horizontal=True,
            key="rev_style",
        )
        rev_agg = df_daily.groupby("date").agg(
            fare=("total_fare", "sum"),
            tips=("total_tips", "sum"),
            tolls=("total_tolls", "sum"),
            cbd_fee=("total_cbd_fee", "sum"),
            cong_surch=("total_cong_surcharge", "sum"),
            airport=("total_airport_fees", "sum"),
        ).reset_index().sort_values("date")

        fig_rev = go.Figure()
        components = [
            ("fare", "Base Fare", AMBER),
            ("tips", "Tips", GREEN),
            ("tolls", "Tolls", CYAN),
            ("cbd_fee", "MTA Congestion Relief Fee", ROSE),
            ("cong_surch", "NYS Congestion Surcharge", VIOLET),
            ("airport", "Airport Fees", BLUE),
        ]
        for col, label, color in components:
            if col in rev_agg.columns:
                if rev_style == "Stacked Bar":
                    fig_rev.add_trace(go.Bar(
                        x=rev_agg["date"], y=rev_agg[col], name=label,
                        marker_color=color, hovertemplate=f"<b>{label}</b><br>$%{{y:,.0f}}<extra></extra>",
                    ))
                else:
                    fig_rev.add_trace(go.Scatter(
                        x=rev_agg["date"], y=rev_agg[col], name=label,
                        mode="lines", line=dict(width=1.2, color=color),
                        stackgroup="rev", hovertemplate=f"<b>{label}</b><br>$%{{y:,.0f}}<extra></extra>",
                    ))
        if rev_style == "Stacked Bar":
            fig_rev.update_layout(barmode="stack")
        plotly_theme_layout(fig_rev, pal, "💰 Daily Revenue Components Comparison", height=380)
        st.plotly_chart(fig_rev, use_container_width=True)

    col3a, col3b = st.columns(2)

    # Visual 2: Hourly congestion fee + weighted speed comparison
    with col3a:
        if not df_cong.empty:
            c_df = df_cong.copy()
            c_df["w_speed"] = c_df["avg_speed_mph"] * c_df["trip_count"]
            cong_hr = c_df.groupby(["pickup_hour", "is_congestion_zone"]).agg(
                w_speed=("w_speed", "sum"),
                trip_count=("trip_count", "sum"),
                total_fee=("total_cbd_fee", "sum"),
            ).reset_index()
            cong_hr["avg_speed"] = cong_hr["w_speed"] / cong_hr["trip_count"].replace(0, np.nan)

            cong_zone = cong_hr[cong_hr["is_congestion_zone"] == 1].sort_values("pickup_hour")
            non_cong_zone = cong_hr[cong_hr["is_congestion_zone"] == 0].sort_values("pickup_hour")

            fig_cong = make_subplots(
                rows=2, cols=1, shared_xaxes=True,
                subplot_titles=["Avg Speed by Zone (mph)", "CBD Congestion Fee Collected ($)"],
            )
            if not cong_zone.empty:
                fig_cong.add_trace(go.Scatter(
                    x=cong_zone["pickup_hour"], y=cong_zone["avg_speed"],
                    name="Congestion Zone", line=dict(color=ROSE, width=2.5), mode="lines+markers",
                ), row=1, col=1)
            if not non_cong_zone.empty:
                fig_cong.add_trace(go.Scatter(
                    x=non_cong_zone["pickup_hour"], y=non_cong_zone["avg_speed"],
                    name="Non-Congestion", line=dict(color=GREEN, width=2.5), mode="lines+markers",
                ), row=1, col=1)
            if not cong_zone.empty:
                fig_cong.add_trace(go.Bar(
                    x=cong_zone["pickup_hour"], y=cong_zone["total_fee"],
                    name="CBD Fee ($)", marker_color=AMBER, opacity=0.85,
                ), row=2, col=1)

            plotly_theme_layout(fig_cong, pal, "⚡ Hourly Speed vs. Congestion Fee Collection", height=400)
            fig_cong.update_xaxes(gridcolor=pal["grid"], tickfont=dict(color=pal["muted"]))
            fig_cong.update_yaxes(gridcolor=pal["grid"], tickfont=dict(color=pal["muted"]))
            st.plotly_chart(fig_cong, use_container_width=True)

    # Visual 3: Payment type shift + weighted tip % by hour
    with col3b:
        if not df_cong.empty and "payment_label" in df_cong.columns:
            p_df = df_cong.copy()
            p_df["valid_tip_w"] = np.where(p_df["avg_tip_pct"].notna(), p_df["trip_count"], 0)
            p_df["w_tip"] = p_df["avg_tip_pct"].fillna(0) * p_df["valid_tip_w"]
            pay_hr = p_df.groupby(["pickup_hour", "payment_label"]).agg(
                trip_count=("trip_count", "sum"),
                w_tip=("w_tip", "sum"),
                valid_tip_w=("valid_tip_w", "sum"),
            ).reset_index()
            pay_hr["avg_tip"] = np.where(
                pay_hr["valid_tip_w"] > 0,
                pay_hr["w_tip"] / pay_hr["valid_tip_w"],
                np.nan,
            )

            top_pays = pay_hr[pay_hr["payment_label"].isin(["Credit Card", "Cash", "Flex Fare"])]
            pay_colors = {"Credit Card": AMBER, "Cash": CYAN, "Flex Fare": VIOLET}

            fig_pay = make_subplots(
                rows=2, cols=1, shared_xaxes=True,
                subplot_titles=["Payment Type Mix by Hour", "Avg Credit Card Tip % by Hour"],
            )
            for ptype, grp in top_pays.groupby("payment_label"):
                grp_s = grp.sort_values("pickup_hour")
                fig_pay.add_trace(go.Scatter(
                    x=grp_s["pickup_hour"], y=grp_s["trip_count"],
                    name=ptype, mode="lines+markers",
                    line=dict(color=pay_colors.get(ptype, SLATE_400), width=2),
                    stackgroup="payment",
                ), row=1, col=1)

            cc_only = top_pays[top_pays["payment_label"] == "Credit Card"].sort_values("pickup_hour")
            if not cc_only.empty:
                fig_pay.add_trace(go.Scatter(
                    x=cc_only["pickup_hour"], y=cc_only["avg_tip"],
                    name="Avg CC Tip %", line=dict(color=GREEN, width=2.5), mode="lines+markers",
                    fill="tozeroy", fillcolor="rgba(16,185,129,0.15)",
                ), row=2, col=1)

            plotly_theme_layout(fig_pay, pal, "💳 Payment Type Shift & Tip % by Hour", height=400)
            fig_pay.update_xaxes(gridcolor=pal["grid"], tickfont=dict(color=pal["muted"]))
            fig_pay.update_yaxes(gridcolor=pal["grid"], tickfont=dict(color=pal["muted"]))
            st.plotly_chart(fig_pay, use_container_width=True)

    st.divider()
    download_button(df_cong, "Download Filtered Gold Data (CSV)", "gold_congestion_filtered.csv", key="dl_p3")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 4: DECISION-MAKER WHAT-IF SIMULATOR
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown('<div class="section-title">🔮 Decision-Maker What-If Policy Simulator</div>', unsafe_allow_html=True)
    st.caption("Simulate the financial impact of congestion pricing & demand policies on NYC taxi and municipal revenues.")

    sim_col, result_col = st.columns([1, 2])

    # Monthly normalization factor based on distinct months in the filtered data
    n_months = max(1, df_overview["date"].dt.to_period("M").nunique()) if (not df_overview.empty and "date" in df_overview.columns) else 1

    with sim_col:
        st.markdown("#### ⚙️ Policy Levers")
        horizon = st.radio(
            "Projection Basis",
            ["Monthly Average", "Full Filtered Period"],
            horizontal=True,
            key="sim_horizon",
        )
        scale = 1.0 / n_months if horizon == "Monthly Average" else 1.0

        fee_adj = st.slider(
            "CBD Congestion Fee Adjustment ($/trip)",
            min_value=-0.75, max_value=3.00, value=0.00, step=0.25,
            help="Adjust the CBD congestion fee relative to baseline",
        )
        demand_surge = st.slider(
            "Projected Peak-Hour Demand Surge",
            min_value=-0.20, max_value=0.30, value=0.00, step=0.05,
            format="%.2f",
            help="Projected demand change as fraction (e.g., 0.10 = +10%, -0.20 = -20%)",
        )
        elasticity = st.slider(
            "Price Elasticity of Demand",
            min_value=-0.50, max_value=0.00, value=-0.30, step=0.05,
            help="How demand responds to fee changes (e.g., -0.30 = 10% fee hike → 3% demand drop)",
        )

        # Compute baseline avg congestion fee on congestion-charged trips
        if not df_cong.empty and "total_cbd_fee" in df_cong.columns:
            total_cbd = df_cong["total_cbd_fee"].sum()
            total_cong_trips = df_cong[df_cong["is_congestion_zone"] == 1]["trip_count"].sum() if "is_congestion_zone" in df_cong.columns else 0
            baseline_avg_cong_fee = total_cbd / total_cong_trips if total_cong_trips > 0 else 2.5
        else:
            baseline_avg_cong_fee = 2.5

        base_kpis_scaled = {
            "total_trips": int(round(kpis["total_trips"] * scale)),
            "gross_revenue": float(kpis["gross_revenue"] * scale),
            "total_congestion_fees": float(kpis["total_congestion_fees"] * scale),
        }

        st.markdown(f"""
        <div style="background:{pal['card']}; border:1px solid {pal['border']}; border-radius:12px; padding:14px; margin-top:16px;">
          <div style="font-size:0.75rem; color:{pal['muted']}; font-weight:600; margin-bottom:8px;">BASELINE ASSUMPTIONS ({horizon.upper()})</div>
          <div style="font-size:0.82rem; color:{pal['text']}; line-height:1.8;">
            Avg CBD fee/charged trip: <b style="color:#F59E0B;">${baseline_avg_cong_fee:.2f}</b><br>
            Baseline trips: <b style="color:#06B6D4;">{base_kpis_scaled['total_trips']:,}</b><br>
            Baseline taxi revenue: <b style="color:#10B981;">{fmt_currency(base_kpis_scaled['gross_revenue'])}</b><br>
            Baseline municipal fees: <b style="color:#F43F5E;">{fmt_currency(base_kpis_scaled['total_congestion_fees'])}</b>
          </div>
        </div>
        """, unsafe_allow_html=True)

    sim_res = simulate_whatif(
        baseline_kpis=base_kpis_scaled,
        congestion_fee_adj=fee_adj,
        demand_surge_pct=demand_surge,
        price_elasticity=elasticity,
        baseline_avg_congestion_fee=baseline_avg_cong_fee,
    )

    with result_col:
        st.markdown("#### 📊 Simulated Outcomes")

        r1, r2, r3 = st.columns(3)
        trip_delta_pct = sim_res["trip_volume_change_pct"]
        rev_delta = sim_res["net_revenue_change"]
        cong_delta = sim_res["simulated_cong_fee_revenue"] - sim_res["baseline_cong_fee_revenue"]

        with r1:
            arrow = "📈" if sim_res["simulated_trips"] >= sim_res["baseline_trips"] else "📉"
            st.markdown(f"""
            <div class="kpi-card kpi-cyan">
              <div class="kpi-label">{arrow} Simulated Trips</div>
              <div class="kpi-value">{fmt_number(sim_res['simulated_trips'])}</div>
              <div class="{'kpi-delta-pos' if trip_delta_pct>=0 else 'kpi-delta-neg'}">{trip_delta_pct:+.1f}% vs baseline</div>
            </div>""", unsafe_allow_html=True)
        with r2:
            arrow = "📈" if sim_res["simulated_revenue"] >= sim_res["baseline_revenue"] else "📉"
            st.markdown(f"""
            <div class="kpi-card kpi-amber">
              <div class="kpi-label">{arrow} Total Taxi Revenue</div>
              <div class="kpi-value">{fmt_currency(sim_res['simulated_revenue'])}</div>
              <div class="{'kpi-delta-pos' if rev_delta>=0 else 'kpi-delta-neg'}">{'+' if rev_delta >= 0 else '-'}{fmt_currency(abs(rev_delta))} vs baseline</div>
            </div>""", unsafe_allow_html=True)
        with r3:
            arrow = "📈" if sim_res["simulated_cong_fee_revenue"] >= sim_res["baseline_cong_fee_revenue"] else "📉"
            st.markdown(f"""
            <div class="kpi-card kpi-rose">
              <div class="kpi-label">{arrow} Municipal Fee Revenue</div>
              <div class="kpi-value">{fmt_currency(sim_res['simulated_cong_fee_revenue'])}</div>
              <div class="{'kpi-delta-pos' if cong_delta>=0 else 'kpi-delta-neg'}">{'+' if cong_delta >= 0 else '-'}{fmt_currency(abs(cong_delta))} vs baseline</div>
            </div>""", unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Side-by-side Baseline vs Simulated comparison across 3 independent-scale facets
        fig_whatif = make_subplots(
            rows=1, cols=3,
            subplot_titles=[
                f"Trip Volume (M) — {horizon}",
                "Total Taxi Revenue ($M)",
                "Municipal Fee Revenue ($M)",
            ],
        )

        metrics_pairs = [
            (sim_res["baseline_trips"] / 1e6, sim_res["simulated_trips"] / 1e6, "M"),
            (sim_res["baseline_revenue"] / 1e6, sim_res["simulated_revenue"] / 1e6, "$M"),
            (sim_res["baseline_cong_fee_revenue"] / 1e6, sim_res["simulated_cong_fee_revenue"] / 1e6, "$M"),
        ]

        for idx, (b_val, s_val, unit) in enumerate(metrics_pairs, start=1):
            sim_color = AMBER if s_val >= b_val else ROSE
            b_txt = f"${b_val:.2f}M" if unit == "$M" else f"{b_val:.2f}M"
            s_txt = f"${s_val:.2f}M" if unit == "$M" else f"{s_val:.2f}M"
            fig_whatif.add_trace(go.Bar(
                x=["Baseline", "Simulated"],
                y=[b_val, s_val],
                marker_color=[pal["bar_baseline"], sim_color],
                text=[b_txt, s_txt],
                textposition="outside",
                textfont=dict(color=pal["text"]),
                showlegend=False,
            ), row=1, col=idx)
            top_y = max(b_val, s_val, 0.01) * 1.25
            fig_whatif.update_yaxes(range=[0, top_y], gridcolor=pal["grid"], tickfont=dict(color=pal["muted"]), row=1, col=idx)
            fig_whatif.update_xaxes(tickfont=dict(color=pal["text"]), row=1, col=idx)

        plotly_theme_layout(fig_whatif, pal, f"⚖️ Baseline vs. Simulated Scenario ({horizon})", height=360)
        st.plotly_chart(fig_whatif, use_container_width=True)

        with st.expander("📋 Simulation Logic Breakdown"):
            fee_pct_chg = (fee_adj / baseline_avg_cong_fee * 100) if baseline_avg_cong_fee > 0 else 0
            st.markdown(f"""
            | Factor | Value |
            |--------|-------|
            | Projection Horizon | {horizon} ({n_months} month(s) in filter) |
            | Fee Adjustment | ${fee_adj:+.2f}/trip |
            | Fee % Change (vs ${baseline_avg_cong_fee:.2f} baseline) | {fee_pct_chg:+.1f}% |
            | Demand from Elasticity ({elasticity:.2f}) | {sim_res['demand_from_elasticity_pct']:+.1f}% |
            | Demand from Surge | {sim_res['demand_from_surge_pct']:+.1f}% |
            | **Total Demand Change** | **{trip_delta_pct:+.1f}%** |
            | **Net Taxi Revenue Δ** | **{'+' if rev_delta>=0 else '-'}{fmt_currency(abs(rev_delta))}** |
            | **Net Municipal Fee Δ** | **{'+' if cong_delta>=0 else '-'}{fmt_currency(abs(cong_delta))}** |
            """)

    st.divider()
    download_button(df_overview, "Download Filtered Gold Data (CSV)", "gold_daily_filtered.csv", key="dl_p4")
