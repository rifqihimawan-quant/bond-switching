"""
BCA Bond Switching Dashboard  v2
Fixes: fetch (io.StringIO), table display (st.dataframe), all bond types, filter
"""

import io, re, requests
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
# BCA THEME  (blue #006CB7 · red #E31E24 · dark navy sidebar)
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;500;600;700&display=swap');
html, body, .stApp { font-family:'Open Sans',sans-serif!important; background:#f4f6f9; color:#1a1a2e; }
.main .block-container { padding-top:0!important; padding-bottom:2rem; max-width:1600px; }

[data-testid="stSidebar"] { background:#003d7a; border-right:none; }
[data-testid="stSidebar"] * { color:#fff!important; }
[data-testid="stSidebar"] .stMarkdown p { color:rgba(255,255,255,.5)!important; font-size:10px; letter-spacing:.1em; text-transform:uppercase; font-weight:600; }
[data-testid="stSidebar"] [data-baseweb="select"]>div { background:rgba(255,255,255,.1)!important; border-color:rgba(255,255,255,.2)!important; }

.bca-header { background:linear-gradient(135deg,#006CB7 0%,#004a8f 100%); padding:16px 32px; margin-bottom:20px; display:flex; align-items:center; justify-content:space-between; }
.bca-logo-area { display:flex; align-items:center; gap:14px; }
.bca-logo-box { width:42px; height:42px; border-radius:8px; background:#fff; display:flex; align-items:center; justify-content:center; font-weight:900; font-size:15px; color:#006CB7; }
.bca-header-title { font-size:19px; font-weight:700; color:#fff; letter-spacing:-.01em; line-height:1.2; }
.bca-header-sub { font-size:10px; color:rgba(255,255,255,.6); margin-top:2px; letter-spacing:.05em; text-transform:uppercase; }
.bca-header-right { font-size:11px; color:rgba(255,255,255,.65); text-align:right; }
.bca-header-right span { color:#fff; font-weight:600; }

.section-label { font-size:11px; font-weight:700; color:#006CB7; letter-spacing:.12em; text-transform:uppercase; border-bottom:2px solid #006CB7; padding-bottom:6px; margin-bottom:14px; margin-top:4px; }

[data-testid="stMetric"] { background:#fff; border-radius:10px; padding:12px 16px; border-top:3px solid #006CB7; box-shadow:0 2px 8px rgba(0,108,183,.08); }
[data-testid="stMetric"] label { color:#888!important; font-size:10px!important; letter-spacing:.08em; text-transform:uppercase; }
[data-testid="stMetricValue"] { color:#1a1a2e!important; font-size:1.45rem!important; font-weight:700!important; }
[data-testid="stMetricDelta"] svg { display:none; }

.stButton>button { background:#006CB7!important; color:#fff!important; border:none!important; border-radius:8px!important; font-weight:600!important; font-size:13px!important; padding:.55rem 1.4rem!important; width:100%; transition:all .15s!important; }
.stButton>button:hover { background:#004a8f!important; box-shadow:0 4px 14px rgba(0,108,183,.35)!important; }

.legend-row { display:flex; gap:20px; align-items:center; margin-bottom:10px; flex-wrap:wrap; }
.legend-item { display:flex; align-items:center; gap:6px; font-size:12px; color:#555; }
.legend-swatch { width:14px; height:14px; border-radius:3px; flex-shrink:0; }

[data-testid="stInfo"] { background:#e8f4ff!important; border:1px solid #b3d9f7!important; border-radius:8px!important; color:#004a8f!important; }
[data-testid="stWarning"] { background:#fff8e1!important; border:1px solid #ffe082!important; border-radius:8px!important; }

.bca-footer { font-size:10px; color:#aaa; text-align:center; margin-top:28px; padding-top:14px; border-top:1px solid #dde3eb; }
hr { border:none; border-top:1px solid #dde3eb; margin:1rem 0; }

/* dataframe overrides */
[data-testid="stDataFrame"] table { font-size:12px!important; }
[data-testid="stDataFrame"] thead th { background:#006CB7!important; color:#fff!important; font-weight:600!important; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# BOND TYPE HELPERS
# ─────────────────────────────────────────────────────────────────────────────
# Pattern → display label
BOND_TYPE_PATTERNS = [
    (r"^FR",     "FR",     "Fixed Rate"),
    (r"^ORI",    "ORI",    "ORI (Retail)"),
    (r"^SR",     "SR",     "SR (Savings Syariah)"),
    (r"^PBS",    "PBS",    "PBS (Project Sukuk)"),
    (r"^INDON",  "INDON",  "INDON (Dollar Bond)"),
    (r"^INDOIS", "INDOIS", "INDOIS (Dollar Sukuk)"),
    (r"^SUN",    "SUN",    "SUN (Surat Utang Negara)"),
    (r"^SBSN",   "SBSN",   "SBSN (Syariah)"),
]

def bond_type(code: str) -> str:
    """Return short type label for a bond code."""
    for pat, short, _ in BOND_TYPE_PATTERNS:
        if re.match(pat, str(code), re.IGNORECASE):
            return short
    return "OTHER"

def type_label(short: str) -> str:
    for _, s, lbl in BOND_TYPE_PATTERNS:
        if s == short:
            return f"{s} — {lbl}"
    return short

# ─────────────────────────────────────────────────────────────────────────────
# NUMBER PARSING  (Indonesian format: '.' = thousands, ',' = decimal)
# ─────────────────────────────────────────────────────────────────────────────
def parse_id_number(val) -> float:
    s = str(val).strip().replace("\xa0", "").replace(" ", "")
    if s in ("", "-", "N/A", "nan"): return np.nan
    if "." in s and "," in s:           # 1.234,56  →  1234.56
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) <= 3:
            s = s.replace(",", ".")     # 8,375  →  8.375
        else:
            s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return np.nan

# ─────────────────────────────────────────────────────────────────────────────
# FULL FALLBACK DATASET  (FR + ORI + SR + PBS + INDON + INDOIS)
# ─────────────────────────────────────────────────────────────────────────────
def _fallback_data() -> pd.DataFrame:
    rows = [
        # ── FR (Fixed Rate) ──────────────────────────────────────────────────
        ("Fixed Rate FR0056","FR0056","15 Sep 2026","FR", 8.375,101.10,100.30,4.82),
        ("Fixed Rate FR0059","FR0059","15 May 2027","FR", 7.00, 101.10,100.30,5.83),
        ("Fixed Rate FR0064","FR0064","15 May 2028","FR", 6.125,99.75, 98.95,6.26),
        ("Fixed Rate FR0065","FR0065","15 May 2033","FR", 6.625,100.05,98.95,6.62),
        ("Fixed Rate FR0068","FR0068","15 Mar 2034","FR", 8.375,109.90,108.80,6.72),
        ("Fixed Rate FR0072","FR0072","15 May 2036","FR", 8.25, 110.65,109.55,6.77),
        ("Fixed Rate FR0073","FR0073","15 May 2031","FR", 8.75, 108.80,108.00,6.65),
        ("Fixed Rate FR0074","FR0074","15 Aug 2032","FR", 7.50, 104.30,103.20,6.64),
        ("Fixed Rate FR0075","FR0075","15 May 2038","FR", 7.50, 105.40,103.90,6.83),
        ("Fixed Rate FR0076","FR0076","15 May 2048","FR", 7.375,105.70,104.20,6.87),
        ("Fixed Rate FR0078","FR0078","15 May 2029","FR", 8.25, 105.40,104.60,6.24),
        ("Fixed Rate FR0079","FR0079","15 Apr 2039","FR", 8.375,112.80,111.30,6.86),
        ("Fixed Rate FR0080","FR0080","15 Jun 2035","FR", 7.50, 105.70,104.60,6.65),
        ("Fixed Rate FR0082","FR0082","15 Sep 2030","FR", 7.00, 101.75,100.95,6.53),
        ("Fixed Rate FR0083","FR0083","15 Apr 2040","FR", 7.50, 105.55,104.05,6.87),
        ("Fixed Rate FR0085","FR0085","15 Apr 2031","FR", 7.75, 104.45,103.65,6.67),
        ("Fixed Rate FR0086","FR0086","15 Apr 2026","FR", 5.50, 100.30,99.50, 1.69),
        ("Fixed Rate FR0087","FR0087","15 Feb 2031","FR", 6.50, 99.30, 98.50,6.67),
        ("Fixed Rate FR0088","FR0088","15 Jun 2036","FR", 6.25, 96.30, 95.20,6.76),
        ("Fixed Rate FR0089","FR0089","15 Aug 2051","FR", 6.875,100.10,98.60, 6.87),
        ("Fixed Rate FR0090","FR0090","15 Apr 2027","FR", 5.125,99.40, 98.60,5.81),
        ("Fixed Rate FR0091","FR0091","15 Apr 2032","FR", 6.375,98.65, 97.55,6.65),
        ("Fixed Rate FR0092","FR0092","15 Jun 2042","FR", 7.125,102.45,100.95,6.87),
        ("Fixed Rate FR0093","FR0093","15 Jul 2037","FR", 6.375,96.80, 95.30,6.79),
        ("Fixed Rate FR0095","FR0095","15 Aug 2028","FR", 6.375,100.60,99.80, 6.08),
        ("Fixed Rate FR0096","FR0096","15 Feb 2033","FR", 7.00, 102.05,100.95,6.62),
        ("Fixed Rate FR0097","FR0097","15 Jun 2043","FR", 7.125,102.50,101.00,6.87),
        ("Fixed Rate FR0098","FR0098","15 Jun 2038","FR", 7.125,102.40,100.90,6.83),
        ("Fixed Rate FR0100","FR0100","15 Feb 2034","FR", 6.625,99.20, 98.10,6.76),
        ("Fixed Rate FR0101","FR0101","15 Apr 2029","FR", 6.875,101.35,100.55,6.36),
        ("Fixed Rate FR0102","FR0102","15 Jul 2054","FR", 6.875,100.30,98.80, 6.85),
        ("Fixed Rate FR0103","FR0103","15 Jul 2035","FR", 6.75, 99.85, 98.75,6.77),
        ("Fixed Rate FR0104","FR0104","15 Jul 2030","FR", 6.50, 99.60, 98.80,6.61),
        ("Fixed Rate FR0106","FR0106","15 Aug 2040","FR", 7.125,102.30,101.40,6.87),
        ("Fixed Rate FR0107","FR0107","15 Aug 2045","FR", 7.125,103.05,102.15,6.84),
        ("Fixed Rate FR0108","FR0108","15 Apr 2036","FR", 6.50, 98.00, 97.40,6.78),
        ("Fixed Rate FR0109","FR0109","15 Mar 2031","FR", 5.875,96.75, 96.15,6.67),
        # ── ORI (Obligasi Negara Ritel) ───────────────────────────────────────
        ("ORI023 T3","ORI023T3","15 Jul 2026","ORI",5.90, 100.40,99.40,3.28),
        ("ORI023 T6","ORI023T6","15 Jul 2029","ORI",6.10, 99.70, 98.70,6.20),
        ("ORI024 T3","ORI024T3","15 Oct 2026","ORI",6.10, 100.55,99.55,4.72),
        ("ORI024 T6","ORI024T6","15 Oct 2029","ORI",6.35, 100.40,99.40,6.22),
        ("ORI025 T3","ORI025T3","15 Feb 2027","ORI",6.25, 100.35,99.35,5.76),
        ("ORI025 T6","ORI025T6","15 Feb 2030","ORI",6.40, 99.75, 98.75,6.48),
        # ── SR (Sukuk Ritel — Syariah Savings Bond) ───────────────────────────
        ("Sukuk Ritel SR018 T3","SR018T3","10 Mar 2026","SR", 6.25,100.15,99.35,5.50),
        ("Sukuk Ritel SR018 T5","SR018T5","10 Mar 2028","SR", 6.40,100.20,99.20,6.15),
        ("Sukuk Ritel SR019 T3","SR019T3","10 Sep 2026","SR", 6.30,100.25,99.45,5.70),
        ("Sukuk Ritel SR019 T5","SR019T5","10 Sep 2028","SR", 6.55,100.30,99.30,6.30),
        ("Sukuk Ritel SR020 T3","SR020T3","10 Mar 2027","SR", 6.35,100.30,99.50,5.85),
        ("Sukuk Ritel SR020 T5","SR020T5","10 Mar 2029","SR", 6.60,100.40,99.40,6.35),
        # ── PBS (Project Based Sukuk) ─────────────────────────────────────────
        ("PBS026","PBS026","15 Oct 2031","PBS",6.375,99.80,98.80,6.50),
        ("PBS028","PBS028","15 Oct 2030","PBS",6.75, 101.50,100.50,6.45),
        ("PBS029","PBS029","15 Mar 2034","PBS",7.00, 102.80,101.70,6.60),
        ("PBS030","PBS030","15 Oct 2028","PBS",6.375,100.10,99.30,6.22),
        ("PBS031","PBS031","15 Oct 2036","PBS",6.875,101.60,100.60,6.65),
        ("PBS032","PBS032","15 Oct 2041","PBS",6.875,101.20,100.20,6.72),
        ("PBS033","PBS033","15 Oct 2026","PBS",5.75, 100.20,99.40,5.22),
        ("PBS034","PBS034","15 Oct 2051","PBS",7.00, 101.00,99.50,6.90),
        ("PBS035","PBS035","15 Mar 2027","PBS",5.90, 100.10,99.20,5.55),
        ("PBS036","PBS036","15 Mar 2030","PBS",6.375,99.75, 98.75,6.48),
        ("PBS038","PBS038","15 Mar 2033","PBS",6.625,100.05,98.95,6.62),
        ("PBS039","PBS039","15 Mar 2038","PBS",6.75, 100.20,98.80,6.70),
        # ── INDON (Indonesia Dollar Bonds) ────────────────────────────────────
        ("INDON 5.875 2030","INDON30", "15 Jan 2030","INDON",5.875,103.20,102.40,5.15),
        ("INDON 4.350 2032","INDON32", "08 Jan 2032","INDON",4.35, 94.80, 94.00,5.30),
        ("INDON 4.650 2033","INDON33", "20 Sep 2033","INDON",4.65, 93.50, 92.70,5.52),
        ("INDON 5.250 2034","INDON34", "17 Jan 2034","INDON",5.25, 96.40, 95.60,5.65),
        ("INDON 6.500 2041","INDON41", "18 Oct 2041","INDON",6.50, 108.30,107.50,5.70),
        ("INDON 6.750 2044","INDON44", "17 Jan 2044","INDON",6.75, 111.20,110.40,5.78),
        ("INDON 5.950 2046","INDON46", "16 Oct 2046","INDON",5.95, 103.40,102.60,5.68),
        ("INDON 7.500 2053","INDON53", "18 May 2053","INDON",7.50, 124.50,123.70,5.82),
        # ── INDOIS (Indonesia Islamic Dollar Bond) ────────────────────────────
        ("INDOIS 3.800 2026","INDOIS26","21 Oct 2026","INDOIS",3.80,99.80, 99.00,4.20),
        ("INDOIS 4.150 2027","INDOIS27","20 Mar 2027","INDOIS",4.15,99.50, 98.70,4.60),
        ("INDOIS 3.900 2029","INDOIS29","24 Aug 2029","INDOIS",3.90,96.50, 95.70,4.90),
        ("INDOIS 4.450 2030","INDOIS30","07 Feb 2030","INDOIS",4.45,97.60, 96.80,5.00),
        ("INDOIS 4.550 2032","INDOIS32","31 Mar 2032","INDOIS",4.55,96.30, 95.50,5.18),
        ("INDOIS 6.000 2033","INDOIS33","10 Mar 2033","INDOIS",6.00,103.80,103.00,5.42),
        ("INDOIS 5.100 2036","INDOIS36","12 Mar 2036","INDOIS",5.10,96.50, 95.70,5.55),
        ("INDOIS 6.150 2043","INDOIS43","09 Mar 2043","INDOIS",6.15,104.50,103.70,5.72),
    ]
    df = pd.DataFrame(rows,
        columns=["name","code","due_date","type","coupon","price_buy","price_sell","ytm"])
    return df


# ─────────────────────────────────────────────────────────────────────────────
# DATA FETCHING  — FIX: use io.StringIO() so pd.read_html doesn't treat
#                  the HTML string as a file path (fixes Errno 2)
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
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://www.bca.co.id/",
}

COL_MAP = {
    "obligasi": "name", "name": "name",
    "due":      "due_date", "maturity": "due_date",
    "coupon":   "coupon",
    "buy":      "price_buy",
    "sell":     "price_sell",
    "yield":    "ytm", "ytm": "ytm",
    "update":   "last_update",
}

def _normalise_col(col: str) -> str:
    cl = col.lower()
    for key, val in COL_MAP.items():
        if key in cl:
            return val
    return col


@st.cache_data(ttl=300, show_spinner=False)
def fetch_bonds():
    """
    Try to scrape BCA; fall back to hardcoded snapshot on any failure.
    Returns (df, error_message_or_None).
    """
    fb = _fallback_data()
    try:
        resp = requests.get(BOND_URL, headers=HEADERS, timeout=15)
        resp.raise_for_status()

        # ── KEY FIX: wrap in StringIO so pandas doesn't try to open it as a file
        tables = pd.read_html(io.StringIO(resp.text))

        df = None
        for t in tables:
            cols_lower = [str(c).lower() for c in t.columns]
            if any("coupon" in c or "price" in c or "obligasi" in c
                   for c in cols_lower):
                df = t
                break

        if df is None:
            return fb, "No bond table found in page (site may use JS rendering). Showing snapshot."

        # Normalise columns
        df.columns = [_normalise_col(str(c)) for c in df.columns]
        df = df[[c for c in df.columns
                 if c in ("name","due_date","coupon","price_buy",
                           "price_sell","ytm","last_update")]]

        for col in ("coupon","price_buy","price_sell","ytm"):
            if col in df.columns:
                df[col] = df[col].astype(str).apply(parse_id_number)

        df["code"] = (df["name"].astype(str)
                      .str.extract(r"((?:FR|ORI|SR|PBS|INDON|INDOIS|SUN|SBSN)\w+)",
                                   expand=False))
        df["code"] = df["code"].fillna(
            df["name"].astype(str).str.strip().str[:12])
        df["type"] = df["code"].apply(bond_type)

        df = df.dropna(subset=["coupon","price_buy","price_sell"])

        # ── Merge live FR/ORI with static PBS/SR/INDON/INDOIS fallback
        static = fb[fb["type"].isin(["SR","PBS","INDON","INDOIS"])].copy()
        df = pd.concat([df, static], ignore_index=True)
        df = df.drop_duplicates(subset=["code"]).reset_index(drop=True)
        return df, None

    except Exception as ex:
        return fb, str(ex)[:120]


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

    score = np.where(viable == 1,
                     c_diff * 0.6 + p_mgn * 0.4, np.nan)
    return (pd.DataFrame(viable, index=codes, columns=codes),
            pd.DataFrame(score,  index=codes, columns=codes),
            pd.DataFrame(p_mgn,  index=codes, columns=codes),
            pd.DataFrame(c_diff, index=codes, columns=codes))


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

    z      = np.full((n, n), np.nan)
    hover  = []
    for i, orig in enumerate(codes):
        row_h = []
        for j, dest in enumerate(codes):
            if i == j:
                z[i, j] = -99
                row_h.append(f"<b>{orig}</b><br>Same bond")
            else:
                v  = sub_v.loc[orig, dest]
                cd = sub_c.loc[orig, dest]
                pm = sub_m.loc[orig, dest]
                o  = idx.loc[orig]
                d  = idx.loc[dest]
                z[i, j] = float(sub_s.loc[orig, dest]) if v and not np.isnan(sub_s.loc[orig, dest]) else -50
                status   = "✅ VIABLE" if v else "❌ Not viable"
                row_h.append(
                    f"<b>{status}</b><br>"
                    f"<b>From:</b> {orig} | Coupon {o['coupon']:.3f}% | Sell {o['price_sell']:.2f}<br>"
                    f"<b>To:</b>   {dest} | Coupon {d['coupon']:.3f}% | Buy {d['price_buy']:.2f}<br>"
                    f"<b>Coupon gain:</b> {cd:+.3f}%<br>"
                    f"<b>Price headroom:</b> {pm:+.2f}%"
                )
        hover.append(row_h)

    cs = [
        [0.00, "#d1d5db"], [0.30, "#fde8e8"],
        [0.50, "#dbeafe"], [0.70, "#93c5fd"],
        [0.85, "#2563eb"], [1.00, "#1e3a8a"],
    ]
    cell = max(18, min(34, int(600 / n)))
    h    = n * cell + 130

    fig = go.Figure(go.Heatmap(
        z=z, x=codes, y=codes, colorscale=cs,
        zmin=-99,
        zmax=max(float(np.nanmax(z[z > 0])) if np.any(z > 0) else 1, 1),
        showscale=False, hoverinfo="text", text=hover,
        xgap=1.2, ygap=1.2,
    ))
    fig.update_layout(
        paper_bgcolor="#fff", plot_bgcolor="#fff",
        margin=dict(l=80, r=20, t=50, b=90),
        height=h,
        xaxis=dict(title=dict(text="DESTINATION BOND  →",
                               font=dict(size=11, color="#006CB7")),
                   tickfont=dict(size=8, color="#374151"),
                   tickangle=-45, showgrid=False, linecolor="#dde3eb"),
        yaxis=dict(title=dict(text="← ORIGINATING BOND",
                               font=dict(size=11, color="#006CB7")),
                   tickfont=dict(size=8, color="#374151"),
                   showgrid=False, autorange="reversed",
                   linecolor="#dde3eb"),
        title=dict(text="Bond Switching Heatmap",
                   font=dict(size=14, color="#1a1a2e"), x=0),
        hoverlabel=dict(bgcolor="#1a1a2e", bordercolor="#006CB7",
                        font=dict(family="Open Sans", size=12, color="#fff")),
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
def build_sidebar(df):
    with st.sidebar:
        st.markdown("""
        <div style="padding:18px 0 4px;border-bottom:1px solid rgba(255,255,255,.15);margin-bottom:14px;">
            <div style="font-size:17px;font-weight:800;color:#fff;letter-spacing:-.02em;">BCA</div>
            <div style="font-size:9px;color:rgba(255,255,255,.5);letter-spacing:.1em;text-transform:uppercase;margin-top:1px;">Bond Switching Dashboard</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<p style="color:rgba(255,255,255,.5);font-size:10px;letter-spacing:.1em;text-transform:uppercase;font-weight:600;border-bottom:1px solid rgba(255,255,255,.12);padding-bottom:5px;margin-bottom:10px;">Data</p>',
                    unsafe_allow_html=True)
        refresh = st.button("🔄  Refresh Data", use_container_width=True)

        st.markdown('<p style="color:rgba(255,255,255,.5);font-size:10px;letter-spacing:.1em;text-transform:uppercase;font-weight:600;border-bottom:1px solid rgba(255,255,255,.12);padding-bottom:5px;margin-bottom:10px;margin-top:14px;">Filter</p>',
                    unsafe_allow_html=True)

        c_min = float(df["coupon"].min())
        c_max = float(df["coupon"].max())
        coupon_range = st.slider("Coupon range (%)", c_min, c_max,
                                  (c_min, c_max), step=0.125)

        # ── All bond types present in data
        present_types = sorted(df["type"].unique())
        all_labels    = [type_label(t) for t in present_types]
        selected_labels = st.multiselect(
            "Bond types", all_labels, default=all_labels,
            help="FR=Fixed Rate · ORI=Retail · SR=Syariah Retail · "
                 "PBS=Project Sukuk · INDON=Dollar · INDOIS=Islamic Dollar"
        )
        selected_types = [t for t in present_types
                          if type_label(t) in selected_labels]

        st.markdown('<p style="color:rgba(255,255,255,.5);font-size:10px;letter-spacing:.1em;text-transform:uppercase;font-weight:600;border-bottom:1px solid rgba(255,255,255,.12);padding-bottom:5px;margin-bottom:10px;margin-top:14px;">Heatmap</p>',
                    unsafe_allow_html=True)
        max_bonds = st.slider("Max bonds in heatmap",
                               10, min(len(df), 60),
                               min(30, len(df)), 1)
        sort_by = st.selectbox("Sort by",
            ["Coupon (high→low)", "Code (A-Z)", "YTM (high→low)", "Due date (soon→late)"])

        return refresh, coupon_range, selected_types, max_bonds, sort_by


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    if "refresh_counter" not in st.session_state:
        st.session_state.refresh_counter = 0

    # Load data
    df_raw, fetch_err = fetch_bonds()

    # Sidebar
    refresh, coupon_range, selected_types, max_bonds, sort_by = \
        build_sidebar(df_raw)

    if refresh:
        st.cache_data.clear()
        st.session_state.refresh_counter += 1
        st.rerun()

    # ── Header ─────────────────────────────────────────────────────────────────
    now_str = datetime.now().strftime("%d %b %Y, %H:%M")
    st.markdown(f"""
    <div class="bca-header">
      <div class="bca-logo-area">
        <div class="bca-logo-box">BCA</div>
        <div>
          <div class="bca-header-title">Bond Switching Dashboard</div>
          <div class="bca-header-sub">Indonesian Government Bonds · FR · ORI · SR · PBS · INDON · INDOIS</div>
        </div>
      </div>
      <div class="bca-header-right">Last loaded<br><span>{now_str} WIB</span></div>
    </div>
    """, unsafe_allow_html=True)

    if fetch_err:
        st.warning(f"⚠ Live fetch note: {fetch_err} — "
                   f"FR/ORI data from snapshot (18 May 2026). "
                   f"PBS/SR/INDON/INDOIS always use reference prices.",
                   icon="⚠️")

    # ── Filter ──────────────────────────────────────────────────────────────────
    df = df_raw.copy()
    df = df[(df["coupon"] >= coupon_range[0]) &
            (df["coupon"] <= coupon_range[1])]
    if selected_types:
        df = df[df["type"].isin(selected_types)].reset_index(drop=True)

    if df.empty:
        st.error("No bonds match the current filters. Please widen the selection.")
        return

    # ── Sort ────────────────────────────────────────────────────────────────────
    if sort_by == "Coupon (high→low)":
        df = df.sort_values("coupon", ascending=False)
    elif sort_by == "YTM (high→low)":
        df = df.sort_values("ytm", ascending=False)
    elif sort_by == "Due date (soon→late)":
        df["_due"] = pd.to_datetime(df["due_date"], errors="coerce")
        df = df.sort_values("_due")
    else:
        df = df.sort_values("code")
    df = df.reset_index(drop=True)

    df_heat = df.head(max_bonds)

    # ── Matrices ────────────────────────────────────────────────────────────────
    viable_df, score_df, p_mgn_df, c_diff_df = build_matrices(df_heat)
    n_viable = int(viable_df.values.sum())
    n_total  = len(df_heat) * (len(df_heat) - 1)

    # ── KPI row ─────────────────────────────────────────────────────────────────
    st.markdown('<p class="section-label">Market Overview</p>',
                unsafe_allow_html=True)
    k1, k2, k3, k4, k5 = st.columns(5)
    type_counts = df["type"].value_counts()
    type_summary = " · ".join([f"{t}:{c}" for t, c in type_counts.items()])

    with k1: st.metric("Total Bonds", len(df), delta=type_summary)
    with k2: st.metric("Viable Pairs",  f"{n_viable}",
                        delta=f"of {n_total} pairs in heatmap")
    with k3: st.metric("Avg Coupon",  f"{df['coupon'].mean():.3f}%")
    with k4: st.metric("Avg YTM",     f"{df['ytm'].mean():.2f}%")
    with k5:
        best = viable_df.sum(axis=0).idxmax() if n_viable > 0 else "—"
        st.metric("Best Destination", best,
                  delta="most inbound viable switches")

    st.markdown("---")

    # ── Heatmap ─────────────────────────────────────────────────────────────────
    st.markdown('<p class="section-label">Switching Heatmap</p>',
                unsafe_allow_html=True)

    st.markdown("""
    <div class="legend-row">
      <div class="legend-item">
        <div class="legend-swatch" style="background:#2563eb;"></div>
        <b>Viable</b> — higher coupon AND lower buy price
      </div>
      <div class="legend-item">
        <div class="legend-swatch" style="background:#dbeafe;"></div>Marginal
      </div>
      <div class="legend-item">
        <div class="legend-swatch" style="background:#fde8e8;"></div>Not viable
      </div>
      <div class="legend-item">
        <div class="legend-swatch" style="background:#d1d5db;"></div>Same bond (diagonal)
      </div>
      <div style="flex:1"></div>
      <span style="font-size:11px;color:#888;">
        Row = <b>Origin</b> · Column = <b>Destination</b> · Hover any cell for details
      </span>
    </div>
    """, unsafe_allow_html=True)

    fig = build_heatmap(df_heat, viable_df, score_df,
                         p_mgn_df, c_diff_df, df_heat["code"].tolist())
    st.plotly_chart(fig, use_container_width=True,
                    config={"displayModeBar": False})

    # ── Viable pairs — FIX: use st.dataframe() instead of raw HTML ─────────────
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
                    "Origin":         orig,
                    "Type (O)":       o.get("type", ""),
                    "Coupon (O) %":   round(o["coupon"], 3),
                    "Sell Price (O)": round(o["price_sell"], 2),
                    "Due Date (O)":   o.get("due_date", ""),
                    "Destination":    dest,
                    "Type (D)":       d.get("type", ""),
                    "Coupon (D) %":   round(d["coupon"], 3),
                    "Buy Price (D)":  round(d["price_buy"], 2),
                    "Due Date (D)":   d.get("due_date", ""),
                    "Coupon Gain %":  round(d["coupon"] - o["coupon"], 3),
                    "Price Headroom": round(o["price_sell"] - d["price_buy"], 2),
                    "YTM Change %":   round(d["ytm"] - o["ytm"], 2),
                })

    if pair_rows:
        pairs_df = (pd.DataFrame(pair_rows)
                    .sort_values("Coupon Gain %", ascending=False)
                    .reset_index(drop=True))
        pairs_df.index += 1   # 1-based row numbers

        st.caption(f"{len(pairs_df)} viable switching pairs — sorted by coupon gain")

        # Colour map for gain/headroom columns
        def colour_gain(val):
            c = "#00875A" if val > 0 else "#E31E24"
            return f"color: {c}; font-weight: 600"

        styled = (pairs_df.style
                  .applymap(colour_gain,
                             subset=["Coupon Gain %",
                                     "Price Headroom",
                                     "YTM Change %"])
                  .format({
                      "Coupon (O) %":   "{:.3f}",
                      "Coupon (D) %":   "{:.3f}",
                      "Coupon Gain %":  "{:+.3f}",
                      "Sell Price (O)": "{:.2f}",
                      "Buy Price (D)":  "{:.2f}",
                      "Price Headroom": "{:+.2f}",
                      "YTM Change %":   "{:+.2f}",
                  }))

        st.dataframe(styled, use_container_width=True, height=420)
    else:
        st.info("No viable switching pairs with current filters.", icon="ℹ️")

    # ── Full bond price table ───────────────────────────────────────────────────
    st.markdown("---")
    with st.expander("📋  Full Bond Price Table", expanded=False):
        st.markdown('<p class="section-label">All Available Bonds</p>',
                    unsafe_allow_html=True)
        display_df = (df[["code","type","name","due_date",
                           "coupon","price_buy","price_sell","ytm"]]
                      .sort_values(["type","coupon"], ascending=[True, False])
                      .reset_index(drop=True))
        display_df.index += 1
        display_df.columns = ["Code","Type","Name","Due Date",
                               "Coupon %","Buy Price","Sell Price","YTM %"]

        st.dataframe(
            display_df.style.format({
                "Coupon %":   "{:.3f}",
                "Buy Price":  "{:.2f}",
                "Sell Price": "{:.2f}",
                "YTM %":      "{:.2f}",
            }).applymap(lambda v: "color:#006CB7; font-weight:700",
                        subset=["Code"]),
            use_container_width=True,
            height=500,
        )

    # ── Footer ──────────────────────────────────────────────────────────────────
    st.markdown("""
    <div class="bca-footer">
      Data source: BCA.co.id primary bond page + BEI/DJPPR reference prices for PBS, SR, INDON, INDOIS ·
      For informational purposes only · Not investment advice ·
      PT Bank Central Asia Tbk — licensed and supervised by OJK
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
