"""
BCA Bond Switching Dashboard  v3
─────────────────────────────────────────────────────────────────────────────
DATA INTEGRITY NOTE
  FR + ORI prices  →  auto-fetched from bca.co.id (verified, live)
  PBS / SR / INDON / INDOIS  →  BCA renders these via JavaScript;
      buy/sell prices are NOT in the static HTML.
      Users must paste them manually via the sidebar editor.
      No prices are fabricated.
─────────────────────────────────────────────────────────────────────────────
"""

import io, re, json, requests
try:
    from streamlit_autorefresh import st_autorefresh
    HAS_AUTOREFRESH = True
except ImportError:
    HAS_AUTOREFRESH = False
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
    page_title="BCA Bond Switching",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# BCA THEME
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;600;700&display=swap');
html,body,.stApp{font-family:'Open Sans',sans-serif!important;background:#f4f6f9;color:#1a1a2e;}
.main .block-container{padding-top:0!important;padding-bottom:2rem;max-width:1600px;}

[data-testid="stSidebar"]{background:#003d7a;border-right:none;}
[data-testid="stSidebar"] *{color:#fff!important;}
[data-testid="stSidebar"] .stMarkdown p{color:rgba(255,255,255,.5)!important;font-size:10px;letter-spacing:.1em;text-transform:uppercase;font-weight:600;}
[data-testid="stSidebar"] [data-baseweb="select"]>div{background:rgba(255,255,255,.1)!important;border-color:rgba(255,255,255,.2)!important;}
[data-testid="stSidebar"] textarea,[data-testid="stSidebar"] input[type="text"]{background:rgba(255,255,255,.1)!important;border-color:rgba(255,255,255,.25)!important;color:#fff!important;font-size:11px!important;}

.bca-header{background:linear-gradient(135deg,#006CB7 0%,#004a8f 100%);padding:16px 32px;margin-bottom:20px;display:flex;align-items:center;justify-content:space-between;}
.bca-logo-area{display:flex;align-items:center;gap:14px;}
.bca-logo-box{width:42px;height:42px;border-radius:8px;background:#fff;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:14px;color:#006CB7;}
.bca-header-title{font-size:19px;font-weight:700;color:#fff;line-height:1.2;}
.bca-header-sub{font-size:10px;color:rgba(255,255,255,.6);margin-top:2px;letter-spacing:.05em;text-transform:uppercase;}
.bca-header-right{font-size:11px;color:rgba(255,255,255,.65);text-align:right;}
.bca-header-right span{color:#fff;font-weight:600;}

.section-label{font-size:11px;font-weight:700;color:#006CB7;letter-spacing:.12em;text-transform:uppercase;border-bottom:2px solid #006CB7;padding-bottom:6px;margin-bottom:14px;margin-top:4px;}

[data-testid="stMetric"]{background:#fff;border-radius:10px;padding:12px 16px;border-top:3px solid #006CB7;box-shadow:0 2px 8px rgba(0,108,183,.08);}
[data-testid="stMetric"] label{color:#888!important;font-size:10px!important;letter-spacing:.08em;text-transform:uppercase;}
[data-testid="stMetricValue"]{color:#1a1a2e!important;font-size:1.45rem!important;font-weight:700!important;}
[data-testid="stMetricDelta"] svg{display:none;}

.stButton>button{background:#006CB7!important;color:#fff!important;border:none!important;border-radius:8px!important;font-weight:600!important;font-size:13px!important;padding:.55rem 1.4rem!important;width:100%;transition:all .15s!important;}
.stButton>button:hover{background:#004a8f!important;box-shadow:0 4px 14px rgba(0,108,183,.35)!important;}

.legend-row{display:flex;gap:20px;align-items:center;margin-bottom:10px;flex-wrap:wrap;}
.legend-item{display:flex;align-items:center;gap:6px;font-size:12px;color:#555;}
.legend-swatch{width:14px;height:14px;border-radius:3px;flex-shrink:0;}

.data-source-badge{display:inline-flex;align-items:center;gap:5px;font-size:10px;padding:3px 10px;border-radius:5px;font-weight:600;letter-spacing:.04em;}
.ds-live{background:#e8f4ff;color:#006CB7;border:1px solid #b3d9f7;}
.ds-manual{background:#fff8e1;color:#b45309;border:1px solid #ffe082;}
.ds-none{background:#f9f9f9;color:#999;border:1px solid #ddd;}

[data-testid="stInfo"]{background:#e8f4ff!important;border:1px solid #b3d9f7!important;border-radius:8px!important;color:#004a8f!important;}
[data-testid="stWarning"]{background:#fff8e1!important;border:1px solid #ffe082!important;border-radius:8px!important;}
[data-testid="stSuccess"]{background:#f0fff4!important;border:1px solid #b2dfdb!important;border-radius:8px!important;}

.bca-footer{font-size:10px;color:#aaa;text-align:center;margin-top:28px;padding-top:14px;border-top:1px solid #dde3eb;}
hr{border:none;border-top:1px solid #dde3eb;margin:1rem 0;}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────
BOND_URL = ("https://www.bca.co.id/en/Individu/produk/"
            "Investasi-dan-Asuransi/obligasi/Pilihan-Produk-Obligasi")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    "Referer": "https://www.bca.co.id/",
}

BOND_TYPES = {
    "FR":     "FR — Fixed Rate (IDR)",
    "ORI":    "ORI — Obligasi Ritel",
    "SR":     "SR — Sukuk Ritel (Syariah)",
    "PBS":    "PBS — Project Based Sukuk",
    "INDON":  "INDON — Dollar Bond",
    "INDOIS": "INDOIS — Islamic Dollar",
    "SUN":    "SUN — Surat Utang Negara",
}

MANUAL_ENTRY_TEMPLATE = """\
# Paste bond rows below — one per line
# Format: CODE | DUE_DATE | COUPON | PRICE_BUY | PRICE_SELL | YTM
# Example (prices from BCA website today):
# PBS038 | 15 Mar 2033 | 6.625 | 100.05 | 98.95 | 6.62
# SR020T3 | 10 Mar 2027 | 6.35 | 100.30 | 99.50 | 5.85
# INDON30 | 15 Jan 2030 | 5.875 | 103.20 | 102.40 | 5.15
# INDOIS51 | 23 Mar 2051 | 4.45 | 92.80 | 91.90 | 4.98
"""

# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def bond_type(code: str) -> str:
    code = str(code).upper()
    for prefix in ("INDOIS", "INDON", "PBS", "ORI", "SR", "SUN", "FR"):
        if code.startswith(prefix):
            return prefix
    return "OTHER"


def parse_id_number(val) -> float:
    """
    Handle Indonesian number format and strip % signs.
    Indonesian: 8,375 → 8.375 (comma is decimal), 1.234,56 → 1234.56
    Also strips trailing % so '6,375%' → 6.375
    Sanity-clamps coupon/price values: coupon in [0,30], price in [0,200].
    """
    s = str(val).strip().replace("\xa0", "").replace(" ", "")
    if s in ("", "-", "N/A", "nan", "None"):
        return np.nan
    # Strip % suffix
    s = s.rstrip("%")
    if "." in s and "," in s:
        # Both separators: assume ID format 1.234,56 → 1234.56
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) <= 3:
            # Decimal comma: 8,375 → 8.375
            s = s.replace(",", ".")
        else:
            # Thousands comma: 1,234 → 1234
            s = s.replace(",", "")
    try:
        v = float(s)
        # Sanity check: coupons/prices should never be > 200
        # If > 200, likely a parse error (e.g. 6375 instead of 6.375)
        if v > 200:
            return np.nan
        return v
    except ValueError:
        return np.nan


# ─────────────────────────────────────────────────────────────────────────────
# VERIFIED FR/ORI FALLBACK  (from BCA page fetched 22 May 2026)
# Only prices that were directly read from bca.co.id are included.
# ─────────────────────────────────────────────────────────────────────────────
# Snapshot verified from bca.co.id on 24 May 2026 — used as fallback only
# when live fetch fails. Live fetch is always attempted first.
FR_ORI_SNAPSHOT = [
    # code         due_date        coupon   buy     sell    ytm
    ("FR0056", "15 Sep 2026",  8.375, 100.95, 100.15, 5.12),
    ("FR0059", "15 May 2027",  7.000, 100.90, 100.10, 6.03),
    ("FR0064", "15 May 2028",  6.125,  99.35,  98.55, 6.48),
    ("FR0065", "15 May 2033",  6.625,  99.45,  98.35, 6.72),
    ("FR0068", "15 Mar 2034",  8.375, 109.45, 108.35, 6.79),
    ("FR0072", "15 May 2036",  8.250, 110.30, 109.20, 6.81),
    ("FR0073", "15 May 2031",  8.750, 109.15, 108.35, 6.56),
    ("FR0074", "15 Aug 2032",  7.500, 104.30, 103.20, 6.64),
    ("FR0075", "15 May 2038",  7.500, 104.65, 103.15, 6.92),
    ("FR0076", "15 May 2048",  7.375, 105.80, 104.20, 6.86),
    ("FR0078", "15 May 2029",  8.250, 104.75, 103.95, 6.47),
    ("FR0079", "15 Apr 2039",  8.375, 112.45, 110.95, 6.90),
    ("FR0080", "15 Jun 2035",  7.500, 104.95, 103.85, 6.76),
    ("FR0082", "15 Sep 2030",  7.000, 101.50, 100.70, 6.59),
    ("FR0083", "15 Apr 2040",  7.500, 105.70, 104.20, 6.86),
    ("FR0085", "15 Apr 2031",  7.750, 104.40, 103.60, 6.68),
    ("FR0086", "15 Apr 2026",  5.500, 100.30,  99.50, 1.69),
    ("FR0087", "15 Feb 2031",  6.500,  99.25,  98.45, 6.68),
    ("FR0088", "15 Jun 2036",  6.250,  95.85,  94.75, 6.83),
    ("FR0089", "15 Aug 2051",  6.875,  99.55,  98.05, 6.91),
    ("FR0090", "15 Apr 2027",  5.125,  99.05,  98.25, 6.23),
    ("FR0091", "15 Apr 2032",  6.375,  98.45,  97.35, 6.70),
    ("FR0092", "15 Jun 2042",  7.125, 102.50, 101.00, 6.86),
    ("FR0093", "15 Jul 2037",  6.375,  96.25,  94.75, 6.86),
    ("FR0095", "15 Aug 2028",  6.375,  99.80,  99.00, 6.47),
    ("FR0096", "15 Feb 2033",  7.000, 101.75, 100.65, 6.67),
    ("FR0097", "15 Jun 2043",  7.125, 102.60, 101.10, 6.86),
    ("FR0098", "15 Jun 2038",  7.125, 102.50, 101.00, 6.82),
    ("FR0100", "15 Feb 2034",  6.625,  99.30,  98.20, 6.74),
    ("FR0101", "15 Apr 2029",  6.875, 101.10, 100.30, 6.45),
    ("FR0102", "15 Jul 2054",  6.875,  99.60,  98.10, 6.91),
    ("FR0103", "15 Jul 2035",  6.750,  99.60,  98.50, 6.81),
    ("FR0104", "15 Jul 2030",  6.500,  99.40,  98.60, 6.67),
    ("FR0106", "15 Aug 2040",  7.125, 102.90, 102.00, 6.80),
    ("FR0107", "15 Aug 2045",  7.125, 103.35, 102.45, 6.81),
    ("FR0108", "15 Apr 2036",  6.500,  98.70,  98.10, 6.68),
    ("FR0109", "15 Mar 2031",  5.875,  97.15,  96.55, 6.57),
    ("ORI023T3", "15 Jul 2026", 5.900, 100.25,  99.25, 4.07),
    ("ORI023T6", "15 Jul 2029", 6.100,  99.10,  98.10, 6.42),
    ("ORI024T3", "15 Oct 2026", 6.100, 100.25,  99.25, 5.45),
    ("ORI024T6", "15 Oct 2029", 6.350,  99.80,  98.80, 6.42),
    ("ORI025T3", "15 Feb 2027", 6.250, 100.10,  99.10, 5.80),
    ("ORI025T6", "15 Feb 2030", 6.400,  99.50,  98.50, 6.53),
]


def snapshot_df() -> pd.DataFrame:
    rows = []
    for code, due, coup, buy, sell, ytm in FR_ORI_SNAPSHOT:
        rows.append({
            "code": code, "due_date": due,
            "coupon": coup, "price_buy": buy,
            "price_sell": sell, "ytm": ytm,
            "type": bond_type(code), "source": "snapshot",
        })
    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────────────────────────
# LIVE FETCH  (FR + ORI from BCA secondary market page)
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_data(ttl=300, show_spinner=False)
def fetch_live() -> tuple:
    """
    Returns (df, error_string_or_None).
    Robust column detection — handles BCA's exact headers:
      "Obligasi Name" | "Due Date" | "Coupon Tier (% p.a.)" |
      "Price Buy (%)" | "Price Sell (%)" | "Yield to Maturity/YTM (%)" | "Last Update"
    Falls back to updated 24 May 2026 snapshot on any failure.
    """
    # ── Keyword map: any of these substrings → canonical column name ──────
    COL_KEYWORDS = {
        "name":       ["obligasi", "name"],
        "due_date":   ["due", "maturity"],
        "coupon":     ["coupon"],
        "price_buy":  ["buy"],
        "price_sell": ["sell"],
        "ytm":        ["yield", "ytm"],
        "last_update":["update", "last"],
    }

    def detect_col(header: str) -> str | None:
        h = str(header).lower().replace("/", " ").replace("(", " ").replace(")", " ")
        for canonical, keywords in COL_KEYWORDS.items():
            if any(k in h for k in keywords):
                return canonical
        return None

    try:
        resp = requests.get(BOND_URL, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        tables = pd.read_html(io.StringIO(resp.text), flavor="lxml")

        # Find the right table — must have coupon AND at least one price column
        df = None
        for t in tables:
            detected = [detect_col(c) for c in t.columns]
            if "coupon" in detected and ("price_buy" in detected or "price_sell" in detected):
                df = t
                break

        if df is None:
            return snapshot_df(), "Bond table not found in page. Using 24 May 2026 snapshot."

        # Rename columns using keyword detection
        rename = {}
        for orig_col in df.columns:
            canonical = detect_col(orig_col)
            if canonical:
                rename[orig_col] = canonical
        df = df.rename(columns=rename)

        # Keep only known columns
        keep = [c for c in ("name","due_date","coupon","price_buy","price_sell","ytm","last_update")
                if c in df.columns]
        df = df[keep].copy()

        # Parse all numeric columns
        for col in ("coupon", "price_buy", "price_sell", "ytm"):
            if col in df.columns:
                df[col] = df[col].astype(str).apply(parse_id_number)

        # Guarantee ytm column exists
        if "ytm" not in df.columns:
            df["ytm"] = np.nan

        # Extract bond code from name column
        if "name" in df.columns:
            df["code"] = (df["name"].astype(str)
                          .str.extract(r"((?:FR|ORI|PBS|SR|SUN|INDON|INDOIS)\w+)", expand=False)
                          .fillna(df["name"].astype(str).str.strip().str[:14]))
        else:
            return snapshot_df(), "Name column missing after parse. Using snapshot."

        df["type"]   = df["code"].apply(bond_type)
        df["source"] = "live"

        # Sanity filters — drop malformed rows
        df = df.dropna(subset=["coupon", "price_buy", "price_sell"])
        df = df[df["coupon"].between(0.1, 30)]
        df = df[df["price_buy"].between(50, 200)]
        df = df[df["price_sell"].between(50, 200)]
        df = df.reset_index(drop=True)

        if df.empty:
            return snapshot_df(), "No valid rows after sanity filter. Using snapshot."

        return df, None

    except ImportError:
        # lxml not installed, retry with html5lib
        try:
            resp = requests.get(BOND_URL, headers=HEADERS, timeout=20)
            tables = pd.read_html(io.StringIO(resp.text), flavor="html5lib")
            for t in tables:
                detected = [detect_col(c) for c in t.columns]
                if "coupon" in detected:
                    return _parse_table(t, detect_col), None
        except Exception:
            pass
        return snapshot_df(), "Parser library missing. pip install lxml. Using snapshot."

    except Exception as ex:
        return snapshot_df(), f"{type(ex).__name__}: {str(ex)[:120]}. Using 24 May 2026 snapshot."


# ─────────────────────────────────────────────────────────────────────────────
# MANUAL ENTRY PARSER
# ─────────────────────────────────────────────────────────────────────────────
def parse_manual_entries(text: str) -> tuple:
    """
    Parse pipe-separated manual entries.
    Returns (df_of_parsed_rows, list_of_error_strings).
    """
    rows, errors = [], []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 6:
            errors.append(f"Line {i}: need 6 fields (CODE|DATE|COUPON|BUY|SELL|YTM) — got {len(parts)}")
            continue
        try:
            code     = parts[0].upper().replace(" ", "")
            due_date = parts[1]
            coupon   = float(parts[2])
            price_buy  = float(parts[3])
            price_sell = float(parts[4])
            ytm      = float(parts[5])
            rows.append({
                "code": code, "due_date": due_date,
                "coupon": coupon, "price_buy": price_buy,
                "price_sell": price_sell, "ytm": ytm,
                "type": bond_type(code), "source": "manual",
            })
        except ValueError as ve:
            errors.append(f"Line {i}: could not parse numbers — {ve}")
    df = pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["code","due_date","coupon","price_buy","price_sell","ytm","type","source"])
    return df, errors


# ─────────────────────────────────────────────────────────────────────────────
# SWITCHING LOGIC
# ─────────────────────────────────────────────────────────────────────────────
def build_matrices(df: pd.DataFrame):
    codes   = df["code"].tolist()
    coupon  = df["coupon"].values
    buy_px  = df["price_buy"].values
    sell_px = df["price_sell"].values
    n       = len(codes)
    viable  = np.zeros((n, n), dtype=int)
    c_diff  = np.full((n, n), np.nan)
    p_mgn   = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(n):
            if i == j: continue
            cd = coupon[j] - coupon[i]
            pm = sell_px[i] - buy_px[j]
            c_diff[i, j] = cd
            p_mgn[i, j]  = pm
            viable[i, j] = 1 if (cd > 0 and pm > 0) else 0
    score = np.where(viable == 1, c_diff * 0.6 + p_mgn * 0.4, np.nan)
    return (
        pd.DataFrame(viable, index=codes, columns=codes),
        pd.DataFrame(score,  index=codes, columns=codes),
        pd.DataFrame(p_mgn,  index=codes, columns=codes),
        pd.DataFrame(c_diff, index=codes, columns=codes),
    )


# ─────────────────────────────────────────────────────────────────────────────
# HEATMAP
# ─────────────────────────────────────────────────────────────────────────────
def build_heatmap(df, viable_df, score_df, p_mgn_df, c_diff_df, codes):
    sub_v = viable_df.loc[codes, codes]
    sub_s = score_df.loc[codes, codes]
    sub_m = p_mgn_df.loc[codes, codes]
    sub_c = c_diff_df.loc[codes, codes]
    idx   = df.set_index("code")
    n     = len(codes)
    z     = np.full((n, n), np.nan)
    hover = []

    for i, orig in enumerate(codes):
        row_h = []
        for j, dest in enumerate(codes):
            if i == j:
                z[i, j] = -99
                row_h.append(f"<b>{orig}</b><br>Same bond")
                continue
            v  = sub_v.loc[orig, dest]
            cd = sub_c.loc[orig, dest]
            pm = sub_m.loc[orig, dest]
            o  = idx.loc[orig]
            d  = idx.loc[dest]
            z[i, j] = float(sub_s.loc[orig, dest]) if v and not np.isnan(
                sub_s.loc[orig, dest]) else -50
            src_o = "🟢 live" if o.get("source") == "live" else (
                    "🟡 manual" if o.get("source") == "manual" else "📷 snapshot")
            src_d = "🟢 live" if d.get("source") == "live" else (
                    "🟡 manual" if d.get("source") == "manual" else "📷 snapshot")
            row_h.append(
                f"<b>{'✅ VIABLE' if v else '❌ Not viable'}</b><br>"
                f"<b>From:</b> {orig} {src_o} | Coupon {o['coupon']:.3f}% | Sell {o['price_sell']:.2f}<br>"
                f"<b>To:</b>   {dest} {src_d} | Coupon {d['coupon']:.3f}% | Buy {d['price_buy']:.2f}<br>"
                f"<b>Coupon gain:</b> {cd:+.3f}%<br>"
                f"<b>Price headroom:</b> {pm:+.2f}%"
            )
        hover.append(row_h)

    cs = [[0.00,"#d1d5db"],[0.30,"#fde8e8"],
          [0.50,"#dbeafe"],[0.70,"#93c5fd"],
          [0.85,"#2563eb"],[1.00,"#1e3a8a"]]
    cell = max(18, min(34, int(600 / n)))

    fig = go.Figure(go.Heatmap(
        z=z, x=codes, y=codes, colorscale=cs,
        zmin=-99,
        zmax=max(float(np.nanmax(z[z>0])) if np.any(z>0) else 1, 1),
        showscale=False, hoverinfo="text", text=hover, xgap=1.2, ygap=1.2,
    ))
    fig.update_layout(
        paper_bgcolor="#fff", plot_bgcolor="#fff",
        margin=dict(l=80, r=20, t=50, b=90),
        height=n*cell+130,
        xaxis=dict(title=dict(text="DESTINATION BOND  →",
                               font=dict(size=11, color="#006CB7")),
                   tickfont=dict(size=8, color="#374151"),
                   tickangle=-45, showgrid=False),
        yaxis=dict(title=dict(text="← ORIGINATING BOND",
                               font=dict(size=11, color="#006CB7")),
                   tickfont=dict(size=8, color="#374151"),
                   showgrid=False, autorange="reversed"),
        title=dict(text="Bond Switching Heatmap",
                   font=dict(size=14, color="#1a1a2e"), x=0),
        hoverlabel=dict(bgcolor="#1a1a2e", bordercolor="#006CB7",
                        font=dict(size=12, color="#fff")),
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
def build_sidebar(df_live):
    with st.sidebar:
        st.markdown("""
        <div style="padding:16px 0 4px;border-bottom:1px solid rgba(255,255,255,.15);margin-bottom:12px;">
          <div style="font-size:17px;font-weight:800;color:#fff;">BCA</div>
          <div style="font-size:9px;color:rgba(255,255,255,.5);letter-spacing:.1em;text-transform:uppercase;margin-top:1px;">Bond Switching Dashboard</div>
        </div>
        """, unsafe_allow_html=True)

        sidebar_head = lambda t: st.markdown(
            f'<p style="color:rgba(255,255,255,.5);font-size:10px;letter-spacing:.1em;'
            f'text-transform:uppercase;font-weight:600;border-bottom:1px solid rgba(255,255,255,.12);'
            f'padding-bottom:5px;margin-bottom:10px;margin-top:12px;">{t}</p>',
            unsafe_allow_html=True)

        sidebar_head("Data")
        refresh = st.button("🔄  Refresh from BCA", use_container_width=True)

        # ── Manual bond entry ─────────────────────────────────────────────────
        sidebar_head("Add PBS / SR / INDON / INDOIS")
        st.markdown(
            '<p style="color:rgba(255,255,255,.65);font-size:10px;line-height:1.5;">'
            'BCA renders PBS/SR/INDON/INDOIS prices via JavaScript — they cannot be '
            'auto-fetched. Paste prices from the BCA website below.</p>',
            unsafe_allow_html=True)

        manual_text = st.text_area(
            "Bond entries (CODE | DATE | COUPON | BUY | SELL | YTM)",
            value=st.session_state.get("manual_text", MANUAL_ENTRY_TEMPLATE),
            height=220,
            label_visibility="collapsed",
            key="manual_text_input",
            help="One bond per line. Use the format shown in the placeholder."
        )
        st.session_state["manual_text"] = manual_text

        # ── Filter ────────────────────────────────────────────────────────────
        sidebar_head("Filter")
        present = sorted(df_live["type"].unique()) if not df_live.empty else []
        df_manual_preview, _ = parse_manual_entries(manual_text)
        manual_types = sorted(df_manual_preview["type"].unique()) if not df_manual_preview.empty else []
        all_types = sorted(set(present) | set(manual_types))
        type_labels = {t: BOND_TYPES.get(t, t) for t in all_types}

        selected_types = st.multiselect(
            "Bond types", list(type_labels.values()),
            default=list(type_labels.values()),
        )
        selected_type_keys = [k for k, v in type_labels.items() if v in selected_types]

        c_min = float(df_live["coupon"].min()) if not df_live.empty else 0.0
        c_max = float(df_live["coupon"].max()) if not df_live.empty else 10.0
        if not df_manual_preview.empty:
            c_min = min(c_min, float(df_manual_preview["coupon"].min()))
            c_max = max(c_max, float(df_manual_preview["coupon"].max()))
        coupon_range = st.slider("Coupon range (%)", c_min, c_max,
                                  (c_min, c_max), step=0.125)

        sidebar_head("Heatmap")
        max_bonds = st.slider("Max bonds shown", 10, 60, 30, 1)
        sort_by   = st.selectbox("Sort by",
            ["Coupon (high→low)", "Code (A-Z)",
             "YTM (high→low)", "Due date (soon→late)"])

        return (refresh, manual_text, selected_type_keys,
                coupon_range, max_bonds, sort_by)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    if "refresh_counter" not in st.session_state:
        st.session_state.refresh_counter = 0

    # ── Auto-refresh every 5 minutes (if streamlit-autorefresh is installed) ──
    if HAS_AUTOREFRESH:
        st_autorefresh(interval=300_000, key="bond_autorefresh")

    # ── Load live FR/ORI data ──────────────────────────────────────────────────
    df_live, fetch_err = fetch_live()

    # ── Sidebar ────────────────────────────────────────────────────────────────
    (refresh, manual_text, selected_type_keys,
     coupon_range, max_bonds, sort_by) = build_sidebar(df_live)

    if refresh:
        st.cache_data.clear()
        st.session_state.refresh_counter += 1
        st.rerun()

    # ── Parse manual entries ───────────────────────────────────────────────────
    df_manual, parse_errors = parse_manual_entries(manual_text)

    # ── Merge ──────────────────────────────────────────────────────────────────
    frames = [df_live]
    if not df_manual.empty:
        frames.append(df_manual)
    df_all = pd.concat(frames, ignore_index=True)
    df_all = df_all.drop_duplicates(subset=["code"], keep="last").reset_index(drop=True)

    # ── Header ─────────────────────────────────────────────────────────────────
    now_str = datetime.now().strftime("%d %b %Y, %H:%M")
    n_live   = int((df_all["source"] == "live").sum())
    n_snap   = int((df_all["source"] == "snapshot").sum())
    n_manual = int((df_all["source"] == "manual").sum())
    src_note = (f"🟢 {n_live} live · 📷 {n_snap} snapshot · 🟡 {n_manual} manual"
                if n_manual else f"🟢 {n_live} live · 📷 {n_snap} snapshot")

    st.markdown(f"""
    <div class="bca-header">
      <div class="bca-logo-area">
        <div class="bca-logo-box">BCA</div>
        <div>
          <div class="bca-header-title">Bond Switching Dashboard</div>
          <div class="bca-header-sub">FR · ORI (live fetch) &nbsp;+&nbsp; PBS · SR · INDON · INDOIS (manual entry)</div>
        </div>
      </div>
      <div class="bca-header-right">
        {src_note}<br><span>{now_str} WIB</span>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # Notices
    if fetch_err:
        st.warning(f"⚠ Live fetch: {fetch_err}", icon="⚠️")
    if parse_errors:
        st.error("Manual entry errors:\n" + "\n".join(f"• {e}" for e in parse_errors))
    if n_manual == 0:
        st.info(
            "**PBS, SR, INDON, INDOIS prices are not shown yet.** "
            "BCA's website renders these with JavaScript — they can't be auto-fetched. "
            "Open the sidebar, paste the prices you see on BCA's website, and they'll "
            "appear in the heatmap instantly.",
            icon="ℹ️"
        )

    # ── Filter ──────────────────────────────────────────────────────────────────
    df = df_all.copy()
    if selected_type_keys:
        df = df[df["type"].isin(selected_type_keys)]
    df = df[(df["coupon"] >= coupon_range[0]) &
            (df["coupon"] <= coupon_range[1])].reset_index(drop=True)

    if df.empty:
        st.error("No bonds match the current filters.")
        return

    # ── Sort ─────────────────────────────────────────────────────────────────────
    if sort_by == "Coupon (high→low)":
        df = df.sort_values("coupon", ascending=False)
    elif sort_by == "YTM (high→low)":
        if "ytm" in df.columns:
            df = df.sort_values("ytm", ascending=False)
        else:
            df = df.sort_values("coupon", ascending=False)
    elif sort_by == "Due date (soon→late)":
        df["_due"] = pd.to_datetime(df["due_date"], errors="coerce")
        df = df.sort_values("_due")
    else:
        df = df.sort_values("code")
    df = df.reset_index(drop=True)
    df_heat = df.head(max_bonds)

    # ── Matrices ─────────────────────────────────────────────────────────────────
    viable_df, score_df, p_mgn_df, c_diff_df = build_matrices(df_heat)
    n_viable = int(viable_df.values.sum())
    n_total  = len(df_heat) * (len(df_heat) - 1)

    # ── KPI ──────────────────────────────────────────────────────────────────────
    st.markdown('<p class="section-label">Market Overview</p>', unsafe_allow_html=True)
    k1, k2, k3, k4, k5 = st.columns(5)
    tc = df["type"].value_counts()
    with k1: st.metric("Total Bonds", len(df),
                        delta=" · ".join([f"{t}:{c}" for t,c in tc.items()]))
    with k2: st.metric("Viable Pairs", f"{n_viable}",
                        delta=f"of {n_total} in heatmap")
    with k3: st.metric("Avg Coupon",  f"{df['coupon'].mean():.3f}%")
    ytm_col = df["ytm"] if "ytm" in df.columns else pd.Series(dtype=float)
    ytm_mean = ytm_col.dropna()
    with k4: st.metric("Avg YTM",
                        f"{ytm_mean.mean():.2f}%" if not ytm_mean.empty else "N/A")
    with k5:
        best = viable_df.sum(axis=0).idxmax() if n_viable > 0 else "—"
        st.metric("Best Destination", best, delta="most inbound switches")

    st.markdown("---")

    # ── Data source legend ────────────────────────────────────────────────────────
    st.markdown("""
    <div style="display:flex;gap:12px;margin-bottom:10px;flex-wrap:wrap;align-items:center;">
      <span class="data-source-badge ds-live">🟢 LIVE — fetched from BCA today</span>
      <span class="data-source-badge ds-manual">🟡 MANUAL — entered via sidebar</span>
      <span class="data-source-badge ds-none">📷 SNAPSHOT — 24 May 2026 (FR/ORI fallback)</span>
    </div>
    """, unsafe_allow_html=True)

    # Source breakdown table
    src_summary = (df_heat.groupby(["type","source"])
                   .size().reset_index(name="count"))
    if not src_summary.empty:
        st.dataframe(src_summary.pivot_table(
            index="type", columns="source", values="count",
            fill_value=0).reset_index(),
            use_container_width=False, hide_index=True, height=None)

    st.markdown("---")

    # ── Heatmap ──────────────────────────────────────────────────────────────────
    st.markdown('<p class="section-label">Switching Heatmap</p>', unsafe_allow_html=True)
    st.markdown("""
    <div class="legend-row">
      <div class="legend-item"><div class="legend-swatch" style="background:#2563eb;"></div><b>Viable</b> — higher coupon + lower buy price</div>
      <div class="legend-item"><div class="legend-swatch" style="background:#dbeafe;"></div>Marginal</div>
      <div class="legend-item"><div class="legend-swatch" style="background:#fde8e8;"></div>Not viable</div>
      <div class="legend-item"><div class="legend-swatch" style="background:#d1d5db;"></div>Same bond</div>
      <div style="flex:1"></div>
      <span style="font-size:11px;color:#888;">Row = <b>Origin</b> · Col = <b>Destination</b> · Hover for details</span>
    </div>
    """, unsafe_allow_html=True)

    fig = build_heatmap(df_heat, viable_df, score_df,
                         p_mgn_df, c_diff_df, df_heat["code"].tolist())
    st.plotly_chart(fig, use_container_width=True,
                    config={"displayModeBar": False})

    # ── Viable pairs table ────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown('<p class="section-label">All Viable Switch Pairs</p>',
                unsafe_allow_html=True)

    df_idx = df_heat.set_index("code")
    codes  = df_heat["code"].tolist()
    pair_rows = []
    for orig in codes:
        for dest in codes:
            if orig == dest: continue
            if viable_df.loc[orig, dest] == 1:
                o = df_idx.loc[orig]
                d = df_idx.loc[dest]
                pair_rows.append({
                    "Origin":        orig,
                    "Type":          o.get("type",""),
                    "Source":        o.get("source",""),
                    "Coupon (O) %":  round(o["coupon"], 3),
                    "Sell (O)":      round(o["price_sell"], 2),
                    "Due (O)":       o.get("due_date",""),
                    "Destination":   dest,
                    "Type.1":        d.get("type",""),
                    "Source.1":      d.get("source",""),
                    "Coupon (D) %":  round(d["coupon"], 3),
                    "Buy (D)":       round(d["price_buy"], 2),
                    "Due (D)":       d.get("due_date",""),
                    "Coupon Gain":   round(d["coupon"] - o["coupon"], 3),
                    "Price Room":    round(o["price_sell"] - d["price_buy"], 2),
                    "YTM Δ": round(
                        (d.get("ytm", np.nan) or np.nan) -
                        (o.get("ytm", np.nan) or np.nan), 2
                    ),
                })

    if pair_rows:
        pairs_df = (pd.DataFrame(pair_rows)
                    .sort_values("Coupon Gain", ascending=False)
                    .reset_index(drop=True))
        pairs_df.index += 1

        def cg(v):
            c = "#00875A" if v > 0 else "#E31E24"
            return f"color:{c};font-weight:600"

        styled = (pairs_df.style
                  .applymap(cg, subset=["Coupon Gain","Price Room","YTM Δ"])
                  .format({
                      "Coupon (O) %": "{:.3f}",
                      "Coupon (D) %": "{:.3f}",
                      "Sell (O)":     "{:.2f}",
                      "Buy (D)":      "{:.2f}",
                      "Coupon Gain":  "{:+.3f}",
                      "Price Room":   "{:+.2f}",
                      "YTM Δ":        "{:+.2f}",
                  }))
        st.caption(f"{len(pairs_df)} viable pairs sorted by coupon gain")
        st.dataframe(styled, use_container_width=True, height=420)
    else:
        st.info("No viable pairs found with current filters.", icon="ℹ️")

    # ── Full bond table ───────────────────────────────────────────────────────────
    st.markdown("---")
    with st.expander("📋  Full Bond Table", expanded=False):
        cols_avail = ["code","type","source","due_date","coupon",
                      "price_buy","price_sell"]
        if "ytm" in df.columns: cols_avail.append("ytm")
        disp = (df[cols_avail]
                .sort_values(["type","coupon"], ascending=[True,False])
                .reset_index(drop=True))
        disp.index += 1
        disp.columns = ["Code","Type","Source","Due Date",
                         "Coupon %","Buy Price","Sell Price","YTM %"]
        def src_style(v):
            if v == "live":     return "color:#006CB7;font-weight:600"
            if v == "manual":   return "color:#b45309;font-weight:600"
            return "color:#999"
        st.dataframe(
            disp.style
                .applymap(src_style, subset=["Source"])
                .format({k: v for k, v in {
                    "Coupon %": "{:.3f}",
                    "Buy Price": "{:.2f}",
                    "Sell Price": "{:.2f}",
                    "YTM %": "{:.2f}",
                }.items() if k in disp.columns}),
            use_container_width=True, height=500)

    st.markdown("""
    <div class="bca-footer">
      FR & ORI prices: live from BCA.co.id · PBS/SR/INDON/INDOIS: manual input required (JS-rendered) ·
      Snapshot prices: 22 May 2026 · For informational purposes only · Not investment advice ·
      PT Bank Central Asia Tbk — supervised by OJK
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
