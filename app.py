"""
BCA Bond Switching Dashboard
Pulls live data from BCA's bond page and renders a switching heatmap.
Switching is viable when:
  - Destination coupon > Origin coupon  AND
  - Destination buy price < Origin sell price
"""

import re
import requests
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="BCA Bond Switching Dashboard",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# BCA THEME — blue #006CB7, red #E31E24, white, light gray
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;600;700&display=swap');

    /* Base */
    html, body, .stApp {
        font-family: 'Open Sans', sans-serif !important;
        background-color: #f4f6f9;
        color: #1a1a2e;
    }
    .main .block-container {
        padding-top: 0 !important;
        padding-bottom: 2rem;
        max-width: 1600px;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: #003d7a;
        border-right: none;
    }
    [data-testid="stSidebar"] * { color: #ffffff !important; }
    [data-testid="stSidebar"] .stMarkdown p { color: rgba(255,255,255,0.55) !important; font-size: 10px; letter-spacing: 0.1em; text-transform: uppercase; font-weight: 600; }
    [data-testid="stSidebar"] label { color: rgba(255,255,255,0.85) !important; font-size: 12px !important; }
    [data-testid="stSidebar"] [data-baseweb="select"] > div { background: rgba(255,255,255,0.1) !important; border-color: rgba(255,255,255,0.2) !important; color: #fff !important; }
    [data-testid="stSidebar"] input { background: rgba(255,255,255,0.1) !important; border-color: rgba(255,255,255,0.2) !important; color: #fff !important; }
    [data-testid="stSidebar"] .stSlider [data-baseweb="slider"] div[role="slider"] { background: #E31E24 !important; }

    /* Top header bar */
    .bca-header {
        background: linear-gradient(135deg, #006CB7 0%, #004a8f 100%);
        padding: 18px 32px;
        margin-bottom: 24px;
        display: flex;
        align-items: center;
        justify-content: space-between;
    }
    .bca-logo-area { display: flex; align-items: center; gap: 14px; }
    .bca-logo-box {
        width: 44px; height: 44px; border-radius: 8px;
        background: #ffffff;
        display: flex; align-items: center; justify-content: center;
        font-weight: 900; font-size: 18px; color: #006CB7;
        letter-spacing: -0.05em;
    }
    .bca-header-title { font-size: 20px; font-weight: 700; color: #ffffff; letter-spacing: -0.01em; line-height: 1.2; }
    .bca-header-sub { font-size: 11px; color: rgba(255,255,255,0.65); margin-top: 2px; letter-spacing: 0.05em; text-transform: uppercase; }
    .bca-header-right { font-size: 11px; color: rgba(255,255,255,0.7); text-align: right; }
    .bca-header-right span { color: #fff; font-weight: 600; }

    /* Section labels */
    .section-label {
        font-size: 11px; font-weight: 700; color: #006CB7;
        letter-spacing: 0.12em; text-transform: uppercase;
        border-bottom: 2px solid #006CB7;
        padding-bottom: 6px; margin-bottom: 14px; margin-top: 4px;
    }

    /* KPI cards */
    .kpi-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-bottom: 20px; }
    .kpi-card {
        background: #ffffff; border-radius: 10px;
        padding: 14px 18px;
        border-top: 3px solid #006CB7;
        box-shadow: 0 2px 8px rgba(0,108,183,0.08);
    }
    .kpi-card.red { border-top-color: #E31E24; }
    .kpi-card.green { border-top-color: #00875A; }
    .kpi-card.amber { border-top-color: #F5A623; }
    .kpi-label { font-size: 10px; font-weight: 600; color: #888; letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 6px; }
    .kpi-val { font-size: 24px; font-weight: 700; color: #1a1a2e; line-height: 1.1; }
    .kpi-sub { font-size: 11px; color: #888; margin-top: 3px; }

    /* Heatmap legend */
    .legend-row { display: flex; gap: 20px; align-items: center; margin-bottom: 10px; flex-wrap: wrap; }
    .legend-item { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #555; }
    .legend-swatch { width: 16px; height: 16px; border-radius: 3px; flex-shrink: 0; }

    /* Table */
    .bond-table { width: 100%; border-collapse: collapse; font-size: 12px; }
    .bond-table th {
        background: #006CB7; color: #fff;
        padding: 9px 12px; text-align: left;
        font-weight: 600; font-size: 11px; letter-spacing: 0.04em;
        border: none;
    }
    .bond-table th.right { text-align: right; }
    .bond-table td { padding: 8px 12px; border-bottom: 1px solid #eef0f3; color: #333; }
    .bond-table td.right { text-align: right; font-variant-numeric: tabular-nums; }
    .bond-table tr:hover td { background: #f0f7ff; }
    .bond-table tr:nth-child(even) td { background: #fafbfc; }
    .bond-table tr:nth-child(even):hover td { background: #f0f7ff; }
    .code-badge {
        background: #e8f4ff; color: #006CB7;
        border-radius: 5px; padding: 2px 8px;
        font-size: 11px; font-weight: 700;
    }
    .yield-badge {
        background: #f0fff4; color: #00875A;
        border-radius: 5px; padding: 2px 8px;
        font-size: 11px; font-weight: 700;
    }

    /* Refresh button */
    .stButton > button {
        background: #006CB7 !important;
        color: #fff !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        padding: 0.55rem 1.4rem !important;
        letter-spacing: 0.02em !important;
        transition: all 0.15s !important;
        width: 100%;
    }
    .stButton > button:hover {
        background: #004a8f !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 14px rgba(0,108,183,0.35) !important;
    }

    /* Multiselect / checkbox */
    [data-testid="stMultiSelect"] label { color: rgba(255,255,255,0.85) !important; }

    /* Info / warning boxes */
    [data-testid="stInfo"] { background: #e8f4ff !important; border: 1px solid #b3d9f7 !important; border-radius: 8px !important; color: #004a8f !important; }
    [data-testid="stWarning"] { background: #fff8e1 !important; border: 1px solid #ffe082 !important; border-radius: 8px !important; }
    [data-testid="stSuccess"] { background: #f0fff4 !important; border: 1px solid #b2dfdb !important; border-radius: 8px !important; }

    /* Expander */
    .streamlit-expanderHeader { background: #f4f6f9 !important; border-radius: 8px !important; border: 1px solid #dde3eb !important; }

    /* Footer */
    .bca-footer { font-size: 10px; color: #aaa; text-align: center; margin-top: 32px; padding-top: 16px; border-top: 1px solid #dde3eb; }

    /* Metric overrides */
    [data-testid="stMetric"] { background: #fff; border-radius: 10px; padding: 12px 16px; border-top: 3px solid #006CB7; box-shadow: 0 2px 8px rgba(0,108,183,0.08); }
    [data-testid="stMetric"] label { color: #888 !important; font-size: 10px !important; letter-spacing: 0.08em; text-transform: uppercase; }
    [data-testid="stMetricValue"] { color: #1a1a2e !important; font-size: 1.5rem !important; font-weight: 700 !important; }
    [data-testid="stMetricDelta"] svg { display: none; }

    hr { border: none; border-top: 1px solid #dde3eb; margin: 1rem 0; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# DATA FETCHING
# ─────────────────────────────────────────────────────────────────────────────

BOND_URL = "https://www.bca.co.id/en/Individu/produk/Investasi-dan-Asuransi/obligasi/Pilihan-Produk-Obligasi"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://www.bca.co.id/",
}


def parse_id_number(val: str) -> float:
    """
    Convert Indonesian-formatted number string to float.
    Indonesian format: thousands sep = '.', decimal sep = ','
    e.g. '1.234,56' → 1234.56   '8,375' → 8.375
    """
    if not val or str(val).strip() in ("-", "", "N/A"):
        return np.nan
    s = str(val).strip().replace(" ", "")
    # If contains both '.' and ',', standard ID format
    if "." in s and "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        # Could be decimal comma (e.g. '8,375' = 8.375) OR thousands (e.g. '1,234')
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) <= 3:
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return np.nan


@st.cache_data(ttl=300, show_spinner=False)
def fetch_bonds() -> pd.DataFrame:
    """
    Scrape the BCA bond table and return a clean DataFrame.
    Falls back to hardcoded snapshot if scraping fails.
    """
    try:
        resp = requests.get(BOND_URL, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        tables = pd.read_html(resp.text)
        # Find table with bond data — look for 'Obligasi' or 'Coupon' column
        df = None
        for t in tables:
            cols = [str(c).lower() for c in t.columns]
            if any("obligasi" in c or "coupon" in c or "price" in c for c in cols):
                df = t
                break
        if df is None:
            raise ValueError("Bond table not found in page")

        # Normalize column names
        col_map = {}
        for c in df.columns:
            cl = str(c).lower()
            if "obligasi" in cl or "name" in cl: col_map[c] = "name"
            elif "due" in cl or "maturity" in cl: col_map[c] = "due_date"
            elif "coupon" in cl: col_map[c] = "coupon"
            elif "buy" in cl: col_map[c] = "price_buy"
            elif "sell" in cl: col_map[c] = "price_sell"
            elif "yield" in cl or "ytm" in cl: col_map[c] = "ytm"
            elif "update" in cl: col_map[c] = "last_update"
        df = df.rename(columns=col_map)

        # Drop checkbox/choose columns
        df = df[[c for c in df.columns if c in
                  ("name","due_date","coupon","price_buy","price_sell","ytm","last_update")]]

        # Parse numbers
        for col in ("coupon","price_buy","price_sell","ytm"):
            if col in df.columns:
                df[col] = df[col].astype(str).apply(parse_id_number)

        # Extract short code (FR0056, ORI023T3, etc.)
        df["code"] = df["name"].astype(str).str.extract(r"((?:FR|ORI|SUN|INDON)\w+)", expand=False)
        df["code"] = df["code"].fillna(df["name"].astype(str).str[:10])

        df = df.dropna(subset=["coupon","price_buy","price_sell"])
        df = df.reset_index(drop=True)
        return df, None

    except Exception as ex:
        # Return hardcoded fallback from the fetched page data
        return _fallback_data(), str(ex)


def _fallback_data() -> pd.DataFrame:
    """Hardcoded snapshot from 18 May 2026 as fallback."""
    rows = [
        ("Fixed Rate Seri FR0056","FR0056","15 Sep 2026",8.375,101.10,100.30,4.82),
        ("Fixed Rate Seri FR0059","FR0059","15 May 2027",7.00, 101.10,100.30,5.83),
        ("Fixed Rate Seri FR0064","FR0064","15 May 2028",6.125,99.75, 98.95,6.26),
        ("Fixed Rate Seri FR0065","FR0065","15 May 2033",6.625,100.05,98.95,6.62),
        ("Fixed Rate Seri FR0068","FR0068","15 Mar 2034",8.375,109.90,108.80,6.72),
        ("Fixed Rate Seri FR0072","FR0072","15 May 2036",8.25, 110.65,109.55,6.77),
        ("Fixed Rate Seri FR0073","FR0073","15 May 2031",8.75, 108.80,108.00,6.65),
        ("Fixed Rate Seri FR0074","FR0074","15 Aug 2032",7.50, 104.30,103.20,6.64),
        ("Fixed Rate Seri FR0075","FR0075","15 May 2038",7.50, 105.40,103.90,6.83),
        ("Fixed Rate Seri FR0076","FR0076","15 May 2048",7.375,105.70,104.20,6.87),
        ("Fixed Rate Seri FR0078","FR0078","15 May 2029",8.25, 105.40,104.60,6.24),
        ("Fixed Rate Seri FR0079","FR0079","15 Apr 2039",8.375,112.80,111.30,6.86),
        ("Fixed Rate Seri FR0080","FR0080","15 Jun 2035",7.50, 105.70,104.60,6.65),
        ("Fixed Rate Seri FR0082","FR0082","15 Sep 2030",7.00, 101.75,100.95,6.53),
        ("Fixed Rate Seri FR0083","FR0083","15 Apr 2040",7.50, 105.55,104.05,6.87),
        ("Fixed Rate Seri FR0085","FR0085","15 Apr 2031",7.75, 104.45,103.65,6.67),
        ("Fixed Rate Seri FR0086","FR0086","15 Apr 2026",5.50, 100.30,99.50, 1.69),
        ("Fixed Rate Seri FR0087","FR0087","15 Feb 2031",6.50, 99.30, 98.50,6.67),
        ("Fixed Rate Seri FR0088","FR0088","15 Jun 2036",6.25, 96.30, 95.20,6.76),
        ("Fixed Rate Seri FR0089","FR0089","15 Aug 2051",6.875,100.10,98.60, 6.87),
        ("Fixed Rate Seri FR0090","FR0090","15 Apr 2027",5.125,99.40, 98.60,5.81),
        ("Fixed Rate Seri FR0091","FR0091","15 Apr 2032",6.375,98.65, 97.55,6.65),
        ("Fixed Rate Seri FR0092","FR0092","15 Jun 2042",7.125,102.45,100.95,6.87),
        ("Fixed Rate Seri FR0093","FR0093","15 Jul 2037",6.375,96.80, 95.30,6.79),
        ("Fixed Rate Seri FR0095","FR0095","15 Aug 2028",6.375,100.60,99.80, 6.08),
        ("Fixed Rate Seri FR0096","FR0096","15 Feb 2033",7.00, 102.05,100.95,6.62),
        ("Fixed Rate Seri FR0097","FR0097","15 Jun 2043",7.125,102.50,101.00,6.87),
        ("Fixed Rate Seri FR0098","FR0098","15 Jun 2038",7.125,102.40,100.90,6.83),
        ("Fixed Rate Seri FR0100","FR0100","15 Feb 2034",6.625,99.20, 98.10,6.76),
        ("Fixed Rate Seri FR0101","FR0101","15 Apr 2029",6.875,101.35,100.55,6.36),
        ("Fixed Rate Seri FR0102","FR0102","15 Jul 2054",6.875,100.30,98.80, 6.85),
        ("Fixed Rate Seri FR0103","FR0103","15 Jul 2035",6.75, 99.85, 98.75,6.77),
        ("Fixed Rate Seri FR0104","FR0104","15 Jul 2030",6.50, 99.60, 98.80,6.61),
        ("Fixed Rate Seri FR0106","FR0106","15 Aug 2040",7.125,102.30,101.40,6.87),
        ("Fixed Rate Seri FR0107","FR0107","15 Aug 2045",7.125,103.05,102.15,6.84),
        ("Fixed Rate Seri FR0108","FR0108","15 Apr 2036",6.50, 98.00, 97.40,6.78),
        ("Fixed Rate Seri FR0109","FR0109","15 Mar 2031",5.875,96.75, 96.15,6.67),
        ("ORI023T3","ORI023T3","15 Jul 2026",5.90, 100.40,99.40, 3.28),
        ("ORI023T6","ORI023T6","15 Jul 2029",6.10, 99.70, 98.70,6.20),
        ("ORI024T3","ORI024T3","15 Oct 2026",6.10, 100.55,99.55, 4.72),
        ("ORI024T6","ORI024T6","15 Oct 2029",6.35, 100.40,99.40, 6.22),
        ("ORI025T3","ORI025T3","15 Feb 2027",6.25, 100.35,99.35, 5.76),
        ("ORI025T6","ORI025T6","15 Feb 2030",6.40, 99.75, 98.75,6.48),
    ]
    df = pd.DataFrame(rows, columns=["name","code","due_date","coupon","price_buy","price_sell","ytm"])
    return df


# ─────────────────────────────────────────────────────────────────────────────
# SWITCHING LOGIC
# ─────────────────────────────────────────────────────────────────────────────

def build_switch_matrix(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Build two matrices (N×N):
      viable[i,j] = 1 if switching FROM bond i TO bond j is viable
      coupon_diff[i,j] = coupon_dest - coupon_orig (signed)
      price_diff[i,j]  = sell_orig - buy_dest  (how much headroom)

    Switching is viable when BOTH:
      1. coupon_dest > coupon_orig
      2. price_buy_dest < price_sell_orig
    """
    codes    = df["code"].tolist()
    coupons  = df["coupon"].values
    buy_px   = df["price_buy"].values
    sell_px  = df["price_sell"].values
    n        = len(codes)

    coupon_diff = np.zeros((n, n))
    price_margin = np.zeros((n, n))
    viable = np.zeros((n, n), dtype=int)

    for i in range(n):       # origin (row)
        for j in range(n):   # destination (col)
            if i == j:
                coupon_diff[i, j] = np.nan
                price_margin[i, j] = np.nan
                continue
            cd = coupons[j] - coupons[i]          # positive = dest has higher coupon
            pm = sell_px[i] - buy_px[j]           # positive = can afford the switch
            coupon_diff[i, j] = cd
            price_margin[i, j] = pm
            viable[i, j] = 1 if (cd > 0 and pm > 0) else 0

    viable_df = pd.DataFrame(viable, index=codes, columns=codes)
    # combined score for heatmap colour depth
    score = np.where(viable == 1, coupon_diff * 0.6 + price_margin * 0.4, np.nan)
    # for non-viable pairs encode as negative
    non_viable = np.where(viable == 0, -1.0, np.nan)
    diag = np.full((n, n), np.nan)
    np.fill_diagonal(diag, 0.0)

    score_df  = pd.DataFrame(score,      index=codes, columns=codes)
    margin_df = pd.DataFrame(price_margin, index=codes, columns=codes)
    coupon_df = pd.DataFrame(coupon_diff,  index=codes, columns=codes)

    return viable_df, score_df, margin_df, coupon_df


# ─────────────────────────────────────────────────────────────────────────────
# HEATMAP CHART
# ─────────────────────────────────────────────────────────────────────────────

def build_heatmap(df, viable_df, score_df, margin_df, coupon_df, show_codes):
    codes    = show_codes
    idx      = [df[df["code"] == c].index[0] for c in codes]
    sub_v    = viable_df.loc[codes, codes]
    sub_s    = score_df.loc[codes, codes]
    sub_m    = margin_df.loc[codes, codes]
    sub_c    = coupon_df.loc[codes, codes]
    sub_df   = df.set_index("code").loc[codes]

    n = len(codes)
    z = np.full((n, n), np.nan)
    custom = []

    for i, orig in enumerate(codes):
        row_custom = []
        for j, dest in enumerate(codes):
            if i == j:
                z[i, j] = -99          # diagonal — same bond
                row_custom.append(("—", "—", "—", "—"))
            elif sub_v.loc[orig, dest] == 1:
                z[i, j] = float(sub_s.loc[orig, dest]) if not np.isnan(sub_s.loc[orig, dest]) else 0
                row_custom.append((
                    f"+{sub_c.loc[orig,dest]:.3f}%",
                    f"{sub_m.loc[orig,dest]:.2f}%",
                    f"Sell {sub_df.loc[orig,'price_sell']:.2f}",
                    f"Buy {sub_df.loc[dest,'price_buy']:.2f}",
                ))
            else:
                z[i, j] = -50         # not viable
                cd = sub_c.loc[orig, dest] if not np.isnan(sub_c.loc[orig, dest]) else 0
                pm = sub_m.loc[orig, dest] if not np.isnan(sub_m.loc[orig, dest]) else 0
                row_custom.append((
                    f"{cd:+.3f}%",
                    f"{pm:.2f}%",
                    f"Sell {sub_df.loc[orig,'price_sell']:.2f}",
                    f"Buy {sub_df.loc[dest,'price_buy']:.2f}",
                ))
        custom.append(row_custom)

    # Color scale: diagonal=gray, not-viable=light pink, viable=blue gradient
    colorscale = [
        [0.00, "#d1d5db"],   # diagonal (gray)
        [0.30, "#fde8e8"],   # not viable (very light red)
        [0.50, "#dbeafe"],   # borderline
        [0.70, "#93c5fd"],   # good
        [0.85, "#2563eb"],   # great
        [1.00, "#1e3a8a"],   # excellent
    ]

    # Build hover text
    hover = []
    for i, orig in enumerate(codes):
        row_h = []
        for j, dest in enumerate(codes):
            if i == j:
                row_h.append(f"<b>{orig}</b><br>Same bond — no switch")
            else:
                cd_val = sub_c.loc[orig, dest]
                pm_val = sub_m.loc[orig, dest]
                viable = sub_v.loc[orig, dest]
                status = "✅ VIABLE SWITCH" if viable else "❌ Not viable"
                orig_data = sub_df.loc[orig]
                dest_data = sub_df.loc[dest]
                row_h.append(
                    f"<b>{status}</b><br>"
                    f"<b>From:</b> {orig}  Coupon {orig_data['coupon']:.3f}%  Sell {orig_data['price_sell']:.2f}<br>"
                    f"<b>To:</b>   {dest}  Coupon {dest_data['coupon']:.3f}%  Buy {dest_data['price_buy']:.2f}<br>"
                    f"<b>Coupon gain:</b> {cd_val:+.3f}%<br>"
                    f"<b>Price headroom:</b> {pm_val:+.2f}%"
                )
        hover.append(row_h)

    cell_size = max(22, min(38, int(640 / n)))
    chart_h   = n * cell_size + 120

    fig = go.Figure(go.Heatmap(
        z=z,
        x=codes,
        y=codes,
        colorscale=colorscale,
        zmin=-99, zmax=max(np.nanmax(z[z > 0]) if np.any(z > 0) else 1, 1),
        showscale=False,
        hoverinfo="text",
        text=hover,
        xgap=1.5,
        ygap=1.5,
    ))

    fig.update_layout(
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        margin=dict(l=80, r=20, t=50, b=80),
        height=chart_h,
        xaxis=dict(
            title=dict(text="DESTINATION BOND  →", font=dict(size=11, color="#006CB7")),
            tickfont=dict(size=9, color="#374151"),
            tickangle=-45,
            side="bottom",
            showgrid=False,
            linecolor="#dde3eb",
        ),
        yaxis=dict(
            title=dict(text="← ORIGINATING BOND", font=dict(size=11, color="#006CB7")),
            tickfont=dict(size=9, color="#374151"),
            showgrid=False,
            autorange="reversed",
            linecolor="#dde3eb",
        ),
        title=dict(
            text="Bond Switching Heatmap",
            font=dict(size=15, color="#1a1a2e", family="Open Sans"),
            x=0,
        ),
        hoverlabel=dict(
            bgcolor="#1a1a2e",
            bordercolor="#006CB7",
            font=dict(family="Open Sans", size=12, color="#ffffff"),
        ),
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────

def build_sidebar(df):
    with st.sidebar:
        st.markdown("""
        <div style="padding: 20px 0 4px; border-bottom: 1px solid rgba(255,255,255,0.15); margin-bottom: 16px;">
            <div style="font-size:18px;font-weight:800;color:#fff;letter-spacing:-0.02em;">BCA</div>
            <div style="font-size:10px;color:rgba(255,255,255,0.55);letter-spacing:0.1em;text-transform:uppercase;margin-top:2px;">Bond Dashboard</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<p style="color:rgba(255,255,255,0.5);font-size:10px;letter-spacing:0.1em;text-transform:uppercase;font-weight:600;border-bottom:1px solid rgba(255,255,255,0.12);padding-bottom:6px;margin-bottom:12px;">Data</p>', unsafe_allow_html=True)

        refresh = st.button("🔄  Refresh Data", use_container_width=True)

        st.markdown('<p style="color:rgba(255,255,255,0.5);font-size:10px;letter-spacing:0.1em;text-transform:uppercase;font-weight:600;border-bottom:1px solid rgba(255,255,255,0.12);padding-bottom:6px;margin-bottom:12px;margin-top:16px;">Filter Bonds</p>', unsafe_allow_html=True)

        all_codes = df["code"].tolist()
        coupon_min, coupon_max = float(df["coupon"].min()), float(df["coupon"].max())
        coupon_range = st.slider(
            "Coupon range (%)",
            min_value=coupon_min, max_value=coupon_max,
            value=(coupon_min, coupon_max), step=0.125,
        )

        bond_types = []
        if df["code"].str.startswith("FR").any(): bond_types.append("FR (Fixed Rate)")
        if df["code"].str.startswith("ORI").any(): bond_types.append("ORI (Retail)")
        selected_types = st.multiselect("Bond type", bond_types, default=bond_types)

        st.markdown('<p style="color:rgba(255,255,255,0.5);font-size:10px;letter-spacing:0.1em;text-transform:uppercase;font-weight:600;border-bottom:1px solid rgba(255,255,255,0.12);padding-bottom:6px;margin-bottom:12px;margin-top:16px;">Heatmap</p>', unsafe_allow_html=True)

        max_bonds = st.slider("Max bonds shown in heatmap", 10, len(all_codes), min(30, len(all_codes)), 1)

        sort_by = st.selectbox("Sort bonds by", ["Code (alphabetical)", "Coupon (high→low)", "YTM (high→low)", "Due date (soon→late)"], index=1)

        show_only_viable = st.checkbox("Highlight viable pairs only", value=False)

        return refresh, coupon_range, selected_types, max_bonds, sort_by, show_only_viable


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    # ── Refresh trigger ──────────────────────────────────────────────────────
    if "force_refresh" not in st.session_state:
        st.session_state.force_refresh = 0

    # ── Load data ─────────────────────────────────────────────────────────────
    result = fetch_bonds()
    if isinstance(result, tuple) and len(result) == 2:
        df_raw, fetch_error = result
    else:
        df_raw, fetch_error = result, None

    # ── Sidebar ───────────────────────────────────────────────────────────────
    refresh, coupon_range, selected_types, max_bonds, sort_by, show_only_viable = build_sidebar(df_raw)

    if refresh:
        st.cache_data.clear()
        st.session_state.force_refresh += 1
        st.rerun()

    # ── Header ────────────────────────────────────────────────────────────────
    now_str = datetime.now().strftime("%d %b %Y, %H:%M")
    st.markdown(f"""
    <div class="bca-header">
        <div class="bca-logo-area">
            <div class="bca-logo-box">BCA</div>
            <div>
                <div class="bca-header-title">Bond Switching Dashboard</div>
                <div class="bca-header-sub">Indonesian Government Bonds · Primary Market · Live BCA Prices</div>
            </div>
        </div>
        <div class="bca-header-right">
            Last loaded<br><span>{now_str} WIB</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if fetch_error:
        st.warning(f"⚠ Live fetch failed ({fetch_error[:80]}…). Showing cached data from 18 May 2026.", icon="⚠️")

    # ── Filter ────────────────────────────────────────────────────────────────
    df = df_raw.copy()
    df = df[(df["coupon"] >= coupon_range[0]) & (df["coupon"] <= coupon_range[1])]

    type_mask = pd.Series([False] * len(df), index=df.index)
    if "FR (Fixed Rate)" in selected_types:
        type_mask |= df["code"].str.startswith("FR")
    if "ORI (Retail)" in selected_types:
        type_mask |= df["code"].str.startswith("ORI")
    df = df[type_mask].reset_index(drop=True)

    if df.empty:
        st.error("No bonds match current filters. Please widen the filters.")
        return

    # ── Sort ──────────────────────────────────────────────────────────────────
    if sort_by == "Coupon (high→low)":
        df = df.sort_values("coupon", ascending=False).reset_index(drop=True)
    elif sort_by == "YTM (high→low)":
        df = df.sort_values("ytm", ascending=False).reset_index(drop=True)
    elif sort_by == "Due date (soon→late)":
        df["_due"] = pd.to_datetime(df["due_date"], format="%d %b %Y", errors="coerce")
        df = df.sort_values("_due").reset_index(drop=True)
    else:
        df = df.sort_values("code").reset_index(drop=True)

    # Limit for heatmap readability
    df_heat = df.head(max_bonds)

    # ── Build switch matrix ────────────────────────────────────────────────────
    viable_df, score_df, margin_df, coupon_df = build_switch_matrix(df_heat)
    n_viable = int(viable_df.values.sum())
    n_total  = len(df_heat) * (len(df_heat) - 1)

    # ── KPI row ────────────────────────────────────────────────────────────────
    st.markdown('<p class="section-label">Market Overview</p>', unsafe_allow_html=True)
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1: st.metric("Total Bonds", f"{len(df)}", delta=f"{len(df_heat)} in heatmap")
    with k2: st.metric("Viable Switch Pairs", f"{n_viable}", delta=f"of {n_total} pairs")
    with k3: st.metric("Avg Coupon", f"{df['coupon'].mean():.3f}%")
    with k4: st.metric("Avg YTM", f"{df['ytm'].mean():.2f}%")
    with k5:
        best_row = viable_df.sum(axis=0).idxmax() if n_viable > 0 else "—"
        st.metric("Best Destination", best_row, delta="most viable inbound switches")

    st.markdown("---")

    # ── Switching heatmap ──────────────────────────────────────────────────────
    st.markdown('<p class="section-label">Switching Heatmap</p>', unsafe_allow_html=True)

    st.markdown("""
    <div class="legend-row">
        <div class="legend-item"><div class="legend-swatch" style="background:#2563eb;"></div>✅ Viable switch (higher coupon + lower buy price)</div>
        <div class="legend-item"><div class="legend-swatch" style="background:#dbeafe;"></div>Marginal</div>
        <div class="legend-item"><div class="legend-swatch" style="background:#fde8e8;"></div>❌ Not viable</div>
        <div class="legend-item"><div class="legend-swatch" style="background:#d1d5db;"></div>Same bond (diagonal)</div>
        <div style="flex:1"></div>
        <div style="font-size:11px;color:#888;">Row = <b>Origin</b> · Column = <b>Destination</b> · Hover for details</div>
    </div>
    """, unsafe_allow_html=True)

    show_codes = df_heat["code"].tolist()
    fig = build_heatmap(df_heat, viable_df, score_df, margin_df, coupon_df, show_codes)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # ── Viable pairs detail table ──────────────────────────────────────────────
    st.markdown("---")
    st.markdown('<p class="section-label">All Viable Switch Pairs</p>', unsafe_allow_html=True)

    pair_rows = []
    df_idx = df_heat.set_index("code")
    for orig in show_codes:
        for dest in show_codes:
            if orig == dest: continue
            if viable_df.loc[orig, dest] == 1:
                o = df_idx.loc[orig]
                d = df_idx.loc[dest]
                gain_coupon = d["coupon"] - o["coupon"]
                headroom    = o["price_sell"] - d["price_buy"]
                ytm_chg     = d["ytm"] - o["ytm"]
                pair_rows.append({
                    "Origin": orig,
                    "Origin Coupon": o["coupon"],
                    "Origin Sell": o["price_sell"],
                    "Origin Due": o.get("due_date",""),
                    "→ Destination": dest,
                    "Dest Coupon": d["coupon"],
                    "Dest Buy": d["price_buy"],
                    "Dest Due": d.get("due_date",""),
                    "Coupon Gain": gain_coupon,
                    "Price Headroom": headroom,
                    "YTM Change": ytm_chg,
                })

    if pair_rows:
        pairs_df = pd.DataFrame(pair_rows).sort_values("Coupon Gain", ascending=False)

        # Filter to show only viable
        st.caption(f"Showing {len(pairs_df)} viable switching pairs sorted by coupon gain")

        header = """
        <table class="bond-table">
        <thead><tr>
            <th>Origin</th><th class="right">Coupon</th><th class="right">Sell@</th><th>Due</th>
            <th></th>
            <th>Destination</th><th class="right">Coupon</th><th class="right">Buy@</th><th>Due</th>
            <th class="right">Coupon Gain</th><th class="right">Price Room</th><th class="right">YTM Δ</th>
        </tr></thead><tbody>
        """
        rows_html = ""
        for _, r in pairs_df.iterrows():
            cg_color = "#00875A" if r["Coupon Gain"] > 0 else "#E31E24"
            pr_color = "#00875A" if r["Price Headroom"] > 0 else "#E31E24"
            yt_color = "#00875A" if r["YTM Change"] > 0 else "#E31E24"
            rows_html += f"""
            <tr>
                <td><span class="code-badge">{r['Origin']}</span></td>
                <td class="right">{r['Origin Coupon']:.3f}%</td>
                <td class="right">{r['Origin Sell']:.2f}</td>
                <td style="color:#888;font-size:11px">{r['Origin Due']}</td>
                <td style="text-align:center;color:#006CB7;font-weight:700;">→</td>
                <td><span class="code-badge">{r['→ Destination']}</span></td>
                <td class="right">{r['Dest Coupon']:.3f}%</td>
                <td class="right">{r['Dest Buy']:.2f}</td>
                <td style="color:#888;font-size:11px">{r['Dest Due']}</td>
                <td class="right" style="color:{cg_color};font-weight:700;">+{r['Coupon Gain']:.3f}%</td>
                <td class="right" style="color:{pr_color};font-weight:700;">{r['Price Headroom']:+.2f}%</td>
                <td class="right" style="color:{yt_color};">{r['YTM Change']:+.2f}%</td>
            </tr>"""
        footer = "</tbody></table>"
        st.markdown(header + rows_html + footer, unsafe_allow_html=True)
    else:
        st.info("No viable switching pairs found with current filter settings.", icon="ℹ️")

    # ── Full bond table ────────────────────────────────────────────────────────
    st.markdown("---")
    with st.expander("📋  Full Bond Price Table", expanded=False):
        st.markdown('<p class="section-label">All Available Bonds</p>', unsafe_allow_html=True)
        tbl_html = """
        <table class="bond-table">
        <thead><tr>
            <th>Code</th><th>Full Name</th><th>Due Date</th>
            <th class="right">Coupon (% p.a.)</th><th class="right">Buy Price (%)</th>
            <th class="right">Sell Price (%)</th><th class="right">YTM (%)</th>
        </tr></thead><tbody>
        """
        df_show = df.sort_values("coupon", ascending=False)
        for _, row in df_show.iterrows():
            tbl_html += f"""
            <tr>
                <td><span class="code-badge">{row['code']}</span></td>
                <td style="font-size:11px;color:#555">{row.get('name', row['code'])}</td>
                <td style="font-size:11px;color:#888">{row.get('due_date','')}</td>
                <td class="right"><b>{row['coupon']:.3f}</b></td>
                <td class="right">{row['price_buy']:.2f}</td>
                <td class="right">{row['price_sell']:.2f}</td>
                <td class="right"><span class="yield-badge">{row['ytm']:.2f}%</span></td>
            </tr>"""
        tbl_html += "</tbody></table>"
        st.markdown(tbl_html, unsafe_allow_html=True)

    # ── Footer ─────────────────────────────────────────────────────────────────
    st.markdown("""
    <div class="bca-footer">
        Data sourced from BCA.co.id · For informational purposes only · Not investment advice ·
        PT Bank Central Asia Tbk is a licensed financial institution regulated by OJK
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
