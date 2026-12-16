import time
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime
import scanner

try:
    import config as local_config
except Exception:
    local_config = None

st.set_page_config(
    page_title="PIYUSH · NSE F&O AI COMMAND DESK",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- FUTURISTIC NEON DARK GLASS THEME ---
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap');
html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
    background-color: #060b16;
    color: #edf3ff;
}
.stApp {
    background: radial-gradient(circle at 15% 10%, #102342 0%, #060b16 48%, #040811 100%);
}
.neon-card {
    background: linear-gradient(160deg, rgba(19, 32, 56, 0.92), rgba(11, 19, 34, 0.96));
    border: 1px solid rgba(56, 189, 248, 0.28);
    box-shadow: 0 0 18px rgba(14, 165, 233, 0.14);
    border-radius: 14px;
    padding: 15px 18px;
    margin-bottom: 12px;
}
.neon-card-gold {
    background: linear-gradient(160deg, rgba(45, 36, 16, 0.94), rgba(16, 22, 36, 0.96));
    border: 1px solid rgba(250, 204, 21, 0.5);
    box-shadow: 0 0 22px rgba(250, 204, 21, 0.18);
    border-radius: 14px;
    padding: 15px 18px;
    margin-bottom: 12px;
}
.grip-banner {
    background: linear-gradient(90deg, rgba(16, 42, 66, 0.95), rgba(24, 58, 92, 0.95));
    border: 1px solid rgba(34, 229, 139, 0.45);
    border-radius: 14px;
    padding: 14px 20px;
    margin-bottom: 14px;
}
.metric-title {
    font-size: 11px;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: #8fa3c4;
    font-weight: 700;
}
.metric-val {
    font-size: 27px;
    font-weight: 800;
    margin-top: 4px;
}
.green-neon { color: #22e58b; text-shadow: 0 0 10px rgba(34,229,139,0.35); }
.red-neon { color: #ff5c75; text-shadow: 0 0 10px rgba(255,92,117,0.35); }
.cyan-neon { color: #38bdf8; text-shadow: 0 0 10px rgba(56,189,248,0.35); }
.gold-neon { color: #facc15; text-shadow: 0 0 10px rgba(250,204,21,0.35); }
.top-banner {
    background: linear-gradient(90deg, rgba(14,28,54,0.95), rgba(20,42,78,0.9), rgba(14,28,54,0.95));
    border: 1px solid rgba(56, 189, 248, 0.35);
    border-radius: 16px;
    padding: 14px 22px;
    margin-bottom: 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
</style>
""", unsafe_allow_html=True)

# --- SAFE SECRETS HELPER ---
def get_broker_secrets():
    shoonya_creds = None
    zerodha_key = ""
    try:
        if "shoonya" in st.secrets:
            shoonya_creds = dict(st.secrets["shoonya"])
        if "ZERODHA_API_KEY" in st.secrets:
            zerodha_key = st.secrets["ZERODHA_API_KEY"]
    except Exception:
        pass

    if shoonya_creds is None and local_config is not None:
        try:
            shoonya_creds = {
                "USER_ID": getattr(local_config, "USER_ID", ""),
                "PASSWORD": getattr(local_config, "PASSWORD", ""),
                "TOTP_SECRET": getattr(local_config, "TOTP_SECRET", ""),
                "VENDOR_CODE": getattr(local_config, "VENDOR_CODE", ""),
                "API_SECRET": getattr(local_config, "API_SECRET", ""),
            }
            if not shoonya_creds["USER_ID"]:
                shoonya_creds = None
        except Exception:
            shoonya_creds = None

    return shoonya_creds, zerodha_key

# --- PASSWORD GATE (Enter Dabate Hi Unlock Hoga) ---
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    c1, c2, c3 = st.columns([1, 1.2, 1])
    with c2:
        st.markdown("<div class='neon-card' style='text-align:center;margin-top:60px;'>", unsafe_allow_html=True)
        st.markdown("## 🛡️ PIYUSH · NSE F&O AI TERMINAL")
        st.caption("Authorized Trading Command Desk")
        with st.form("login_form", clear_on_submit=False):
            pwd = st.text_input("Access Password Daalein", type="password", placeholder="••••••••••")
            submitted = st.form_submit_button("🔓 Unlock Terminal", width="stretch", type="primary")
            if submitted:
                if pwd == "Piyush@2026":
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("Galat Password! Dobara check karein.")
        st.markdown("</div>", unsafe_allow_html=True)
    st.stop()

def make_sentiment_gauge(score_val, title_text="MARKET BREADTH"):
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score_val,
        number={'suffix': "%", 'font': {'size': 25, 'color': '#edf3ff'}},
        title={'text': title_text, 'font': {'size': 12, 'color': '#94a3b8'}},
        gauge={
            'axis': {'range': [0, 100], 'tickwidth': 1, 'tickcolor': "#475569"},
            'bar': {'color': "#38bdf8", 'thickness': 0.25},
            'bgcolor': "rgba(15, 23, 42, 0.6)",
            'borderwidth': 1,
            'bordercolor': "#334155",
            'steps': [
                {'range': [0, 35], 'color': "rgba(255, 92, 117, 0.55)"},
                {'range': [35, 65], 'color': "rgba(250, 204, 21, 0.45)"},
                {'range': [65, 100], 'color': "rgba(34, 229, 139, 0.55)"}
            ],
        }
    ))
    fig.update_layout(height=205, margin=dict(l=18, r=18, t=36, b=8), paper_bgcolor="rgba(0,0,0,0)", font={'color': "#edf3ff"})
    return fig

# --- SIDEBAR ---
with st.sidebar:
    st.markdown("### 🔄 LIVE AUTO-REFRESH")
    auto_refresh = st.toggle("Auto-Refresh Chalu Rakhein", value=True)
    refresh_sec = st.selectbox("Refresh Interval (Seconds)", [15, 30, 60, 120], index=1)

    st.divider()
    st.markdown("### 🎛️ SECTION ADD / REMOVE")
    sec_special_1 = st.checkbox("⭐ LIST 1: F&O > ±2% & OI > +7% (Pakad)", value=True)
    sec_special_2 = st.checkbox("⭐ LIST 2: High Delivery + Pre-Open (6 Days)", value=True)
    sec_overview = st.checkbox("1. Market Overview & Gauges", value=True)
    sec_gainers = st.checkbox("2. Top Gainers & Losers", value=True)
    sec_oi = st.checkbox("3. NSE OI Dashboard (PCR & Max Pain)", value=True)
    sec_futures = st.checkbox("4. Futures Buildup Scanner", value=True)
    sec_delivery = st.checkbox("5. Delivery Scanner (Today vs Prev)", value=True)
    sec_pressure = st.checkbox("6. Heavy Buying & Selling Pressure (Time Log)", value=True)
    sec_extra = st.checkbox("7. Indicators, Volume & Broker Order", value=True)

    st.divider()
    st.markdown("### 🔄 DUAL BROKER SWITCH")
    broker_mode = st.selectbox("Execution Routing", ["Auto (Shoonya -> Zerodha)", "Shoonya Only", "Zerodha Only"])

    shoonya_creds, default_z_key = get_broker_secrets()
    shoonya_api = None
    if shoonya_creds:
        shoonya_api, sh_status = scanner.connect_shoonya(shoonya_creds)
        st.caption(f"🟢 {sh_status}" if shoonya_api else f"🟡 {sh_status}")
    else:
        st.caption("🟡 Shoonya offline (NSE/YF Live Data Active)")

    with st.expander("🟠 Zerodha Kite Backup Setup"):
        z_api_key = st.text_input("Kite API Key", value=default_z_key, type="password")
        z_token = st.text_input("Daily Access Token", type="password")
        zerodha_api = None
        if z_api_key and z_token:
            zerodha_api, z_status = scanner.connect_zerodha(z_api_key, z_token)
            st.caption(z_status)

    st.divider()
    st.markdown("### 💰 RISK & POSITION SIZER")
    capital = st.number_input("Trading Capital (₹)", min_value=10000, value=100000, step=10000)
    risk_pct = st.slider("Max Risk Per Trade (%)", 0.5, 3.0, 1.0, 0.25)
    leverage = st.selectbox("Intraday Margin (MIS)", [1.0, 3.0, 5.0], index=2)
    st.info(f"Per-Trade Max SL Limit: **₹{capital * risk_pct / 100:,.0f}**")

    st.divider()
    if "custom_notes" not in st.session_state:
        st.session_state.custom_notes = []
    new_sec = st.text_input("Naya Custom Card Jodein", placeholder="e.g. Bank Nifty 53000 Levels")
    if st.button("➕ Add Custom Section", width="stretch") and new_sec.strip():
        st.session_state.custom_notes.append(new_sec.strip())

# --- TOP HEADER ---
now_dt = datetime.now()
now_str = now_dt.strftime('%d %b %Y | %H:%M:%S IST')
time_only = now_dt.strftime('%H:%M:%S')
status_badge = f"● AUTO-REFRESH ON ({refresh_sec}s)" if auto_refresh else "⏸ AUTO-REFRESH PAUSED"

st.markdown(f"""
<div class="top-banner">
  <div>
    <span style="font-size:21px;font-weight:800;color:#38bdf8;">⚡ PIYUSH · NSE F&O AI COMMAND DESK</span><br>
    <span style="font-size:12px;color:#94a3b8;">Last Updated: <b style="color:#edf3ff;">{now_str}</b> · Time-Stamped Buy/Sell Pressure · 6-Day Delivery Tracker</span>
  </div>
  <div>
    <span style="background:rgba(34,229,139,0.15);border:1px solid #22e58b;color:#22e58b;padding:6px 14px;border-radius:20px;font-size:12px;font-weight:700;">{status_badge}</span>
  </div>
</div>
""", unsafe_allow_html=True)

col_btn1, col_btn2, col_btn3 = st.columns([1.2, 2, 1.2])
with col_btn1:
    refresh_now = st.button("🚀 SCAN NOW (INSTANT)", type="primary", width="stretch")
with col_btn2:
    search_stock = st.text_input("🔍 Kisi bhi F&O Stock ko Search karein", placeholder="Type RELIANCE, SBIN, LUPIN, COFORGE...")
with col_btn3:
    oi_index_choice = st.selectbox("OI Dashboard Index", ["NIFTY", "BANKNIFTY"])
if "piv_ema_df" not in st.session_state:
    st.session_state.piv_ema_df = pd.DataFrame()
if "piv_ema_vwap_df" not in st.session_state:
    st.session_state.piv_ema_vwap_df = pd.DataFrame()
if "ema9_vwap_df" not in st.session_state:
    st.session_state.ema9_vwap_df = pd.DataFrame()
with st.spinner("Live market data refresh ho raha hai..."):
    st.session_state.indices = scanner.fetch_indices()
    st.session_state.scan_df, st.session_state.hist_df, st.session_state.piv_ema_df, st.session_state.piv_ema_vwap_df, st.session_state.ema9_vwap_df = scanner.scan_full_market(capital, risk_pct, leverage)
    st.session_state.oi_data = scanner.fetch_nse_option_chain(oi_index_choice)

df = st.session_state.scan_df.copy()
hist_df = st.session_state.hist_df.copy()
piv_ema_df = st.session_state.piv_ema_df.copy()
piv_ema_vwap_df = st.session_state.piv_ema_vwap_df.copy()
ema9_vwap_df = st.session_state.ema9_vwap_df.copy()
# --- PRESSURE TIME-SERIES TRACKER (25% / 50% Crossover + Badh Raha vs Ghat Raha) ---
if "prev_pressure_map" not in st.session_state:
    st.session_state.prev_pressure_map = {}
if "pressure_crossover_log" not in st.session_state:
    st.session_state.pressure_crossover_log = []
if "pressure_momentum_log" not in st.session_state:
    st.session_state.pressure_momentum_log = []

if not df.empty:
    df["Sell Pressure %"] = (100.0 - df["Buy Pressure %"]).round(1)
    curr_map = {}
    new_momentum_rows = []

    for _, r in df.iterrows():
        sym = r["Symbol"]
        bp = float(r["Buy Pressure %"])
        sp = float(r["Sell Pressure %"])
        ltp = float(r["LTP"])
        chg = float(r["Chg %"])
        curr_map[sym] = {"bp": bp, "sp": sp, "ltp": ltp, "time": time_only}

        prev = st.session_state.prev_pressure_map.get(sym)
        prev_bp = prev["bp"] if prev else 50.0
        prev_sp = prev["sp"] if prev else 50.0
        prev_time = prev["time"] if prev else "Initial"

        # 1) Check 25% & 50% Thresholds (Buy ya Sell Pressure)
        if bp >= 50.0 and prev_bp < 50.0:
            st.session_state.pressure_crossover_log.insert(0, {
                "Time (IST)": time_only, "Symbol": sym, "LTP": ltp, "Chg %": chg,
                "Trigger Alert": "🟢 BUY PRESSURE > 50% CROSS", "Buy %": bp, "Sell %": sp
            })
        elif bp >= 25.0 and prev_bp < 25.0:
            st.session_state.pressure_crossover_log.insert(0, {
                "Time (IST)": time_only, "Symbol": sym, "LTP": ltp, "Chg %": chg,
                "Trigger Alert": "🟡 BUY PRESSURE > 25% CROSS", "Buy %": bp, "Sell %": sp
            })

        if sp >= 50.0 and prev_sp < 50.0:
            st.session_state.pressure_crossover_log.insert(0, {
                "Time (IST)": time_only, "Symbol": sym, "LTP": ltp, "Chg %": chg,
                "Trigger Alert": "🔴 SELL PRESSURE > 50% CROSS", "Buy %": bp, "Sell %": sp
            })
        elif sp >= 25.0 and prev_sp < 25.0:
            st.session_state.pressure_crossover_log.insert(0, {
                "Time (IST)": time_only, "Symbol": sym, "LTP": ltp, "Chg %": chg,
                "Trigger Alert": "🟠 SELL PRESSURE > 25% CROSS", "Buy %": bp, "Sell %": sp
            })

        # 2) Kis Time Par Kaunsa Badh Raha Hai vs Ghat Raha Hai
        diff_bp = round(bp - prev_bp, 1)
        if diff_bp > 0:
            direction = f"📈 BADH RAHA HAI (+{diff_bp}%)"
        elif diff_bp < 0:
            direction = f"📉 GHAT RAHA HAI ({diff_bp}%)"
        else:
            direction = "➖ STABLE (0.0%)"

        new_momentum_rows.append({
            "Current Time": time_only,
            "Prev Time": prev_time,
            "Symbol": sym,
            "LTP": ltp,
            "Chg %": chg,
            "Buy Pressure %": bp,
            "Sell Pressure %": sp,
            "Change (Badh/Ghat)": diff_bp,
            "Live Status": direction
        })

    # Agar pehla scan hai toh top >50% aur >25% stocks ko initial log mein dikhayein
    if not st.session_state.pressure_crossover_log:
        for _, r in df.iterrows():
            bp = float(r["Buy Pressure %"])
            sp = float(r["Sell Pressure %"])
            if bp >= 50.0:
                st.session_state.pressure_crossover_log.append({
                    "Time (IST)": time_only, "Symbol": r["Symbol"], "LTP": r["LTP"], "Chg %": r["Chg %"],
                    "Trigger Alert": "🟢 BUY PRESSURE > 50%", "Buy %": bp, "Sell %": sp
                })
            elif sp >= 50.0:
                st.session_state.pressure_crossover_log.append({
                    "Time (IST)": time_only, "Symbol": r["Symbol"], "LTP": r["LTP"], "Chg %": r["Chg %"],
                    "Trigger Alert": "🔴 SELL PRESSURE > 50%", "Buy %": bp, "Sell %": sp
                })
            elif bp >= 25.0 or sp >= 25.0:
                tag = "🟡 BUY > 25%" if bp >= sp else "🟠 SELL > 25%"
                st.session_state.pressure_crossover_log.append({
                    "Time (IST)": time_only, "Symbol": r["Symbol"], "LTP": r["LTP"], "Chg %": r["Chg %"],
                    "Trigger Alert": tag, "Buy %": bp, "Sell %": sp
                })

    st.session_state.pressure_crossover_log = st.session_state.pressure_crossover_log[:120]
    st.session_state.pressure_momentum_log = new_momentum_rows
    st.session_state.prev_pressure_map = curr_map

if search_stock.strip() and not df.empty:
    df = df[df["Symbol"].str.contains(search_stock.strip().upper())]
    if not hist_df.empty:
        hist_df = hist_df[hist_df["Symbol"].str.contains(search_stock.strip().upper())]

# Index Strip
idx_data = st.session_state.indices
ic1, ic2, ic3 = st.columns(3)
for col, (iname, info) in zip([ic1, ic2, ic3], idx_data.items()):
    clr = "green-neon" if info["chg"] >= 0 else "red-neon"
    arrow = "▲" if info["chg"] >= 0 else "▼"
    with col:
        st.markdown(f"<div class='neon-card'><div class='metric-title'>{iname}</div><div class='metric-val {clr}'>{info['ltp']:,.2f} <span style='font-size:15px;'>{arrow} {info['chg']:+.2f}%</span></div></div>", unsafe_allow_html=True)

# ==============================================================================
# SPECIAL LIST 1: CUSTOM F&O MOVER + OI CHANGE + ADVANCE/DECLINE PAKAD INDICATOR
# ==============================================================================
if sec_special_1:
    from datetime import datetime
    import pytz

    ist_now = datetime.now(pytz.timezone("Asia/Kolkata"))
    data_date_str = ist_now.strftime("%d %b %Y (%a) | %I:%M:%S %p IST")

    st.markdown("### 🎯 SPECIAL LIST 1: CUSTOM F&O MOVER + OI CHANGE & MARKET PAKAD")
    st.caption(f"📅 **Data Date & Time:** {data_date_str}")

    # 1. User Custom Controls (Apne hisab se Price % aur OI % set karein)
    c_p1, c_oi1 = st.columns(2)
    with c_p1:
        custom_price_pct = st.number_input(
            "Minimum Price Change % (±)",
            min_value=0.0, max_value=20.0, value=2.0, step=0.5, key="sl1_price_input"
        )
    with c_oi1:
        custom_oi_pct = st.number_input(
            "Minimum OI Change % (+)",
            min_value=0.0, max_value=100.0, value=7.0, step=0.5, key="sl1_oi_input"
        )

    # 2. Automatic Fallback: Agar main 'df' fail/empty ho toh NSE Live Match data use karein
    active_df = df.copy() if (df is not None and len(df) > 5) else pd.DataFrame()
    data_source_label = "Primary Scanner Feed"

    if active_df.empty:
        # Check karein ki session_state mein NSE Live Match data saved hai ya fetch kar sakte hain
        match_df = st.session_state.get("nse_match_df", pd.DataFrame())
        if match_df is not None and not match_df.empty:
            active_df = match_df.rename(columns={
                "Price Chg %": "Chg %",
                "OI Chg %": "OI Chg %"
            })
            data_source_label = "NSE Live Match Backup Feed"

    st.caption(f"📡 **Active Feed:** {data_source_label}")

    if not active_df.empty and "Chg %" in active_df.columns:
        fno_up = int((active_df["Chg %"] > 0).sum())
        fno_down = int((active_df["Chg %"] < 0).sum())
        fno_unch = int((active_df["Chg %"] == 0).sum())

        st.markdown(f"**▲ ADVANCE: {fno_up} | ▼ DECLINE: {fno_down} | ■ UNCHANGED: {fno_unch}**")

        if fno_up > fno_down * 1.35:
            st.success(f"🟢 BULLS (BUYERS) KI PAKAD MAJBOOT HAI ({fno_up} UP vs {fno_down} DOWN)")
        elif fno_down > fno_up * 1.35:
            st.error(f"🔴 BEARS (SELLERS) KI PAKAD MAJBOOT HAI ({fno_down} DOWN vs {fno_up} UP)")
        else:
            st.warning(f"🟡 MIXED / SIDEWAYS MARKET ({fno_up} UP vs {fno_down} DOWN)")

        # Custom Filter Apply karein
        oi_col = "OI Chg %" if "OI Chg %" in active_df.columns else None
        if oi_col:
            sl1_gainers = active_df[(active_df["Chg %"] >= custom_price_pct) & (active_df[oi_col] >= custom_oi_pct)]
            sl1_losers  = active_df[(active_df["Chg %"] <= -custom_price_pct) & (active_df[oi_col] >= custom_oi_pct)]

            col_g, col_l = st.columns(2)
            with col_g:
                st.markdown(f"#### 🚀 TOP GAINERS (> +{custom_price_pct}%) + OI (> +{custom_oi_pct}%) — [{len(sl1_gainers)} Stocks]")
                if not sl1_gainers.empty:
                    st.dataframe(sl1_gainers, use_container_width=True, hide_index=True)
                else:
                    st.info("Abhi is filter par koi Gainer match nahi hua.")
            with col_l:
                st.markdown(f"#### 🔻 TOP LOSERS (< -{custom_price_pct}%) + OI (> +{custom_oi_pct}%) — [{len(sl1_losers)} Stocks]")
                if not sl1_losers.empty:
                    st.dataframe(sl1_losers, use_container_width=True, hide_index=True)
                else:
                    st.info("Abhi is filter par koi Loser match nahi hua.")
    else:
        st.warning("⚠️ Live data load ho raha hai—neeche 'Refresh NSE OI + Gainer/Loser Match' ya upar 'SCAN NOW' dabayein.")

# ==============================================================================
# SPECIAL LIST 2: YESTERDAY HIGH DELIVERY + TODAY PRE-OPEN + 6-DAY PERSISTENCE
# ==============================================================================
if sec_special_2 and not df.empty:
    st.markdown("### 📦 SPECIAL LIST 2: PICHLE DIN HIGH DELIVERY + AAJ PRE-OPEN MOVER & 6-DAY RECORD")
    tab_today_deliv, tab_6day_track = st.tabs([
        "🔥 Aaj Ki List (Yesterday High Delivery + Today Pre-Open)",
        "📅 6 Din Ka Data (Kaunsa Stock Kitne Din Raha)"
    ])

    with tab_today_deliv:
        deliv_preopen_today = df[(df["Deliv % (Prev)"] >= 50.0) & (df["Pre-Open %"].abs() >= 0.8)].sort_values("Deliv % (Prev)", ascending=False)
        if not deliv_preopen_today.empty:
            st.dataframe(
                deliv_preopen_today[[
                    "Symbol", "LTP", "Deliv % (Prev)", "Deliv Qty (Prev)",
                    "Pre-Open %", "Chg %", "Deliv % (Today)", "OI Chg %", "SL", "Auto Qty"
                ]],
                width="stretch",
                hide_index=True
            )
        else:
            st.info("Abhi filter ke mutabik koi stock match nahi hua—neeche 6-Day History tab mein pichle 6 dinon ka poora record dekhein.")

    with tab_6day_track:
        if not hist_df.empty:
            st.dataframe(
                hist_df[[
                    "Symbol", "LTP", "6 Din Mein Kitne Din Raha",
                    "Yesterday Deliv %", "Today Pre-Open %", "Today Chg %", "6-Day Timeline"
                ]],
                width="stretch",
                hide_index=True
            )
        else:
            st.info("6-Day history data load ho raha hai.")

# ==============================================================================
# 1. MARKET OVERVIEW & SPEEDOMETER GAUGES
# ==============================================================================
if sec_overview and not df.empty:
    st.markdown("### 📊 1. MARKET OVERVIEW & SENTIMENT GAUGE")
    fno_up = int((df["Chg %"] > 0).sum())
    fno_down = int((df["Chg %"] < 0).sum())
    fno_unch = int((df["Chg %"] == 0).sum())
    tot_stocks = len(df)
    bull_score = round((fno_up / max(tot_stocks, 1)) * 100, 1)

    m1, m2, m3, m4, m5 = st.columns([1, 1, 1, 1, 1.4])
    m1.markdown(f"<div class='neon-card'><div class='metric-title'>F&O UP</div><div class='metric-val green-neon'>{fno_up}</div></div>", unsafe_allow_html=True)
    m2.markdown(f"<div class='neon-card'><div class='metric-title'>F&O DOWN</div><div class='metric-val red-neon'>{fno_down}</div></div>", unsafe_allow_html=True)
    m3.markdown(f"<div class='neon-card'><div class='metric-title'>UNCHANGED</div><div class='metric-val gold-neon'>{fno_unch}</div></div>", unsafe_allow_html=True)
    m4.markdown(f"<div class='neon-card'><div class='metric-title'>TOTAL STOCKS</div><div class='metric-val cyan-neon'>{tot_stocks}</div></div>", unsafe_allow_html=True)
    with m5:
        st.plotly_chart(make_sentiment_gauge(bull_score, "MARKET BREADTH (BULLISH %)"), width="stretch")

# ==============================================================================
# 2. TOP GAINERS & LOSERS
# ==============================================================================
if sec_gainers and not df.empty:
    st.markdown("### 🏆 2. TOP GAINERS & LOSERS")
    g_col, l_col = st.columns(2)
    top_g = df.sort_values("Chg %", ascending=False).head(8)
    top_l = df.sort_values("Chg %", ascending=True).head(8)
    with g_col:
        st.dataframe(top_g[["Symbol", "LTP", "Chg %", "Pre-Open %", "OI Chg %", "SL", "Auto Qty", "Trend"]],
                     column_config={"Trend": st.column_config.LineChartColumn("Trend (7D)")}, width="stretch", hide_index=True)
    with l_col:
        st.dataframe(top_l[["Symbol", "LTP", "Chg %", "Pre-Open %", "OI Chg %", "SL", "Auto Qty", "Trend"]],
                     column_config={"Trend": st.column_config.LineChartColumn("Trend (7D)")}, width="stretch", hide_index=True)

# ==============================================================================
# 3. NSE OI DASHBOARD (CUSTOM ANY F&O STOCK + NIFTY / BANKNIFTY)
# ==============================================================================
if sec_oi:
    st.markdown("### 🎯 3. CUSTOM NSE OI & OPTION CHAIN DASHBOARD (INDEX + ANY F&O STOCK)")
    oi_c1, oi_c2, oi_c3 = st.columns([1.3, 1.5, 1.2])
    with oi_c1:
        oi_pick_list = ["NIFTY", "BANKNIFTY"] + (df["Symbol"].tolist() if not df.empty else scanner.FNO_STOCKS)
        selected_oi_drop = st.selectbox("List Se Index / F&O Stock Chunein:", oi_pick_list, index=0)
    with oi_c2:
        custom_oi_txt = st.text_input("Ya Kisi Bhi Stock Ka Naam Type Karein:", placeholder="e.g. INDUSINDBK, RELIANCE, HAL, SBIN...")
    with oi_c3:
        st.markdown("<div style='padding-top:28px;'></div>", unsafe_allow_html=True)
        fetch_custom_oi_btn = st.button("🔎 Load Stock OI Data", width="stretch")

    target_oi_sym = custom_oi_txt.strip().upper() if custom_oi_txt.strip() else selected_oi_drop
    spot_hint_val = None
    if not df.empty and target_oi_sym in df["Symbol"].values:
        spot_hint_val = float(df.loc[df["Symbol"] == target_oi_sym, "LTP"].iloc[0])

    oi = scanner.fetch_nse_option_chain(target_oi_sym, spot_hint=spot_hint_val)

    # Top Header Info Strip
    st.markdown(f"""
    <div class="neon-card" style="padding:10px 18px;border-color:rgba(56,189,248,0.45);">
        <span style="font-size:18px;font-weight:800;color:#38bdf8;">📌 {oi['symbol']}</span>   |  
        Spot / LTP: <b style="color:#edf3ff;font-size:16px;">₹{oi['spot']:,.2f}</b>   |  
        Net Call OI Chg: <b class="green-neon">{oi['call_chg_oi']:+,}</b>   |  
        Net Put OI Chg: <b class="red-neon">{oi['put_chg_oi']:+,}</b>
    </div>
    """, unsafe_allow_html=True)

    # 6 Metric Cards: Total Call OI, Total Put OI, PCR Ratio, Max Pain, Support (PE), Resistance (CE)
    o1, o2, o3, o4, o5, o6 = st.columns(6)
    o1.markdown(f"<div class='neon-card'><div class='metric-title'>TOTAL CALL OI</div><div class='metric-val green-neon'>{oi['call_oi']:,}</div></div>", unsafe_allow_html=True)
    o2.markdown(f"<div class='neon-card'><div class='metric-title'>TOTAL PUT OI</div><div class='metric-val red-neon'>{oi['put_oi']:,}</div></div>", unsafe_allow_html=True)
    o3.markdown(f"<div class='neon-card'><div class='metric-title'>PCR RATIO</div><div class='metric-val cyan-neon'>{oi['pcr']}</div></div>", unsafe_allow_html=True)
    o4.markdown(f"<div class='neon-card'><div class='metric-title'>MAX PAIN</div><div class='metric-val gold-neon'>{oi['max_pain']}</div></div>", unsafe_allow_html=True)
    o5.markdown(f"<div class='neon-card'><div class='metric-title'>SUPPORT (PE)</div><div class='metric-val green-neon'>{oi['support']}</div></div>", unsafe_allow_html=True)
    o6.markdown(f"<div class='neon-card'><div class='metric-title'>RESISTANCE (CE)</div><div class='metric-val red-neon'>{oi['resistance']}</div></div>", unsafe_allow_html=True)

    oc_left, oc_right = st.columns([1.45, 1])
    with oc_left:
        st.dataframe(oi["df"], width="stretch", hide_index=True)
    with oc_right:
        fig_oi = go.Figure()
        fig_oi.add_trace(go.Bar(x=oi["df"]["Strike"].astype(str), y=oi["df"]["Call OI"], name="Call OI", marker_color="#22e58b"))
        fig_oi.add_trace(go.Bar(x=oi["df"]["Strike"].astype(str), y=oi["df"]["Put OI"], name="Put OI", marker_color="#ff5c75"))
        fig_oi.update_layout(
            title=f"{oi['symbol']} · Call vs Put OI Distribution",
            barmode="group",
            height=330,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15,23,42,0.5)",
            font=dict(color="#edf3ff"),
            margin=dict(l=10, r=10, t=40, b=10)
        )
        st.plotly_chart(fig_oi, width="stretch")
# ==============================================================================
# 4. FUTURES SCANNER
# ==============================================================================
if sec_futures and not df.empty:
    st.markdown("### ⚡ 4. FUTURES BUILDUP SCANNER")
    ft1, ft2, ft3, ft4 = st.tabs(["🟢 Long Buildup", "🔴 Short Buildup", "🚀 Short Covering", "⚠️ Long Unwinding"])
    cols_fut = ["Symbol", "LTP", "Chg %", "OI Chg %", "Pivot", "SL", "Auto Qty"]
    with ft1:
        st.dataframe(df[df["Futures Signal"] == "Long Buildup"].sort_values("OI Chg %", ascending=False)[cols_fut], width="stretch", hide_index=True)
    with ft2:
        st.dataframe(df[df["Futures Signal"] == "Short Buildup"].sort_values("OI Chg %", ascending=False)[cols_fut], width="stretch", hide_index=True)
    with ft3:
        st.dataframe(df[df["Futures Signal"] == "Short Covering"].sort_values("Chg %", ascending=False)[cols_fut], width="stretch", hide_index=True)
    with ft4:
        st.dataframe(df[df["Futures Signal"] == "Long Unwinding"].sort_values("Chg %", ascending=True)[cols_fut], width="stretch", hide_index=True)

# ==============================================================================
# 5. DELIVERY SCANNER (TODAY VS PREVIOUS DAY)
# ==============================================================================
if sec_delivery and not df.empty:
    st.markdown("### 📦 5. DELIVERY SCANNER (TODAY VS PREVIOUS DAY)")
    deliv_filter = st.radio("Filter:", ["All Stocks", "High Delivery (>55%)", "Delivery Increase", "Delivery Decrease"], horizontal=True)
    ddf = df.copy()
    if deliv_filter == "High Delivery (>55%)":
        ddf = ddf[ddf["Deliv % (Today)"] >= 55.0]
    elif deliv_filter == "Delivery Increase":
        ddf = ddf[ddf["Deliv Diff %"] > 0]
    elif deliv_filter == "Delivery Decrease":
        ddf = ddf[ddf["Deliv Diff %"] < 0]
    st.dataframe(ddf.sort_values("Deliv % (Today)", ascending=False)[["Symbol", "LTP", "Chg %", "Deliv Qty (Today)", "Traded Qty (Today)", "Deliv % (Today)", "Deliv Qty (Prev)", "Traded Qty (Prev)", "Deliv % (Prev)", "Deliv Diff %"]], width="stretch", hide_index=True)

# ==============================================================================
# 6. HEAVY BUYING & SELLING SCANNER (25% / 50% TIME LOG + BADH RAHA VS GHAT RAHA)
# ==============================================================================
if sec_pressure and not df.empty:
    st.markdown("### 🔥 6. HEAVY BUYING & SELLING PRESSURE (EXACT TIME LOG & RISING/FALLING)")
    p1, p2, p3, p4 = st.tabs([
        "⏱️ 25% & 50% Crossover Time Log",
        "📈 Badh Raha Hai vs 📉 Ghat Raha Hai (By Time)",
        "🟢 Live Buy Pressure (>25% / >50%)",
        "🔴 Live Sell Pressure (>25% / >50%)"
    ])

    with p1:
        st.caption("Exact IST Time jab kisi stock ka Buy ya Sell Pressure 25% ya 50% ke upar gaya:")
        if st.session_state.pressure_crossover_log:
            log_df = pd.DataFrame(st.session_state.pressure_crossover_log)
            if search_stock.strip():
                log_df = log_df[log_df["Symbol"].str.contains(search_stock.strip().upper())]
            st.dataframe(log_df, width="stretch", hide_index=True)
        else:
            st.info("Crossover data record ho raha hai...")

    with p2:
        st.caption("Har refresh cycle par kis time kaunsa stock badh raha hai (Buy Pressure rise) aur kaunsa ghat raha hai (Buy Pressure drop):")
        mom_df = pd.DataFrame(st.session_state.pressure_momentum_log)
        if not mom_df.empty:
            if search_stock.strip():
                mom_df = mom_df[mom_df["Symbol"].str.contains(search_stock.strip().upper())]
            c_up, c_dn = st.columns(2)
            with c_up:
                st.markdown("**📈 Kis Time Kaunsa Badh Raha Hai (Rising Momentum)**")
                rising = mom_df[mom_df["Change (Badh/Ghat)"] >= 0].sort_values(["Change (Badh/Ghat)", "Buy Pressure %"], ascending=False)
                st.dataframe(rising[["Current Time", "Symbol", "LTP", "Buy Pressure %", "Change (Badh/Ghat)", "Live Status"]], width="stretch", hide_index=True)
            with c_dn:
                st.markdown("**📉 Kis Time Kaunsa Ghat Raha Hai (Falling Momentum)**")
                falling = mom_df[mom_df["Change (Badh/Ghat)"] < 0].sort_values(["Change (Badh/Ghat)", "Sell Pressure %"], ascending=[True, False])
                st.dataframe(falling[["Current Time", "Symbol", "LTP", "Sell Pressure %", "Change (Badh/Ghat)", "Live Status"]], width="stretch", hide_index=True)

    p_cols = ["Symbol", "LTP", "Chg %", "Buy Pressure %", "Sell Pressure %", "Bid Qty", "Ask Qty", "Vol Ratio"]
    with p3:
        buy_level = st.radio("Buy Pressure Level:", ["25% Se Upar (>25%)", "50% Se Upar (>50%)"], horizontal=True)
        thresh_b = 50.0 if "50%" in buy_level else 25.0
        st.dataframe(df[df["Buy Pressure %"] >= thresh_b].sort_values("Buy Pressure %", ascending=False)[p_cols], width="stretch", hide_index=True)
    with p4:
        sell_level = st.radio("Sell Pressure Level:", ["25% Se Upar (>25%)", "50% Se Upar (>50%)"], horizontal=True)
        thresh_s = 50.0 if "50%" in sell_level else 25.0
        st.dataframe(df[df["Sell Pressure %"] >= thresh_s].sort_values("Sell Pressure %", ascending=False)[p_cols], width="stretch", hide_index=True)

# ==============================================================================
# 7. EXTRA: INDICATORS, VOLUME LEADERS, WATCHLIST & 1-CLICK ORDER
# ==============================================================================
if sec_extra and not df.empty:
    st.markdown("### ⚡ 7. 5-MIN PIVOT + 9 EMA & VWAP, VOLUME LEADERS, CUSTOM FILTER & ORDER")
    ex_vwap, ex_piv, ex_ev, ex2, ex3, ex4 = st.tabs([
        f"🔥 1. Pivot + 9 EMA + VWAP ({len(piv_ema_vwap_df)})",
        f"📌 2. Pivot + 9 EMA Only ({len(piv_ema_df)})",
        f"⚡ 3. 9 EMA + VWAP Only ({len(ema9_vwap_df)})",
        "📊 Volume Leaders",
        "⭐ Custom Filter",
        "⚡ 1-Click Order"
    ])
    with ex_vwap:
        st.caption("✅ **STRONG BUY:** 5m Close > Pivot & Low > 9 EMA & Close > VWAP  |  🔻 **STRONG SELL:** 5m Close < Pivot & High < 9 EMA & Close < VWAP")
        if not piv_ema_vwap_df.empty:
            f_v = st.radio("Signal Filter (List 2):", ["All", "STRONG BUY", "STRONG SELL"], horizontal=True, key="f_vwap_setup")
            show_v = piv_ema_vwap_df if f_v == "All" else piv_ema_vwap_df[piv_ema_vwap_df["Signal"] == f_v]
            st.dataframe(show_v, use_container_width=True, hide_index=True)
        else:
            st.info("Abhi koi stock Pivot + 9 EMA + VWAP teeno conditions poori nahi kar raha.")
    with ex_piv:
        st.caption("✅ **BUY:** 5m Close > Pivot & Low > 9 EMA  |  🔻 **SELL:** 5m Close < Pivot & High < 9 EMA")
        if not piv_ema_df.empty:
            f_p = st.radio("Signal Filter (List 1):", ["All", "BUY", "SELL"], horizontal=True, key="f_piv_setup")
            show_p = piv_ema_df if f_p == "All" else piv_ema_df[piv_ema_df["Signal"] == f_p]
            st.dataframe(show_p, use_container_width=True, hide_index=True)
        else:
            st.info("Abhi koi stock Pivot + 9 EMA condition poori nahi kar raha.")
    with ex_ev:
        st.caption("✅ **BUY:** 5m Close > 9 EMA & Low > 9 EMA & Close > VWAP  |  🔻 **SELL:** 5m Close < 9 EMA & High < 9 EMA & Close < VWAP")
        if not ema9_vwap_df.empty:
            f_ev = st.radio("Signal Filter (List 3):", ["All", "BUY", "SELL"], horizontal=True, key="f_ev_setup")
            show_ev = ema9_vwap_df if f_ev == "All" else ema9_vwap_df[ema9_vwap_df["Signal"] == f_ev]
            st.dataframe(show_ev, use_container_width=True, hide_index=True)
        else:
            st.info("Abhi koi stock 9 EMA + VWAP condition poori nahi kar raha.") 
        with ex2:
         st.dataframe(df.sort_values("Volume", ascending=False)[["Symbol", "LTP", "Chg %", "Volume", "Vol Ratio", "OI Chg %"]].head(15), width="stretch", hide_index=True)
    with ex3:
        c_f1, c_f2 = st.columns(2)
        min_chg = c_f1.number_input("Min Price Change %", value=2.0, step=0.5)
        min_oi = c_f2.number_input("Min OI Change %", value=7.0, step=1.0)
        st.dataframe(df[(df["Chg %"].abs() >= min_chg) & (df["OI Chg %"] >= min_oi)][["Symbol", "LTP", "Chg %", "OI Chg %", "Futures Signal", "SL", "Auto Qty"]], width="stretch", hide_index=True)
    with ex4:
        oc1, oc2, oc3, oc4 = st.columns([1.5, 1, 1, 1])
        ord_sym = oc1.selectbox("Select Stock", df["Symbol"].tolist())
        ord_side = oc2.selectbox("Side", ["BUY", "SELL"])
        default_q = int(df[df["Symbol"] == ord_sym]["Auto Qty"].iloc[0])
        ord_qty = oc3.number_input("Quantity", min_value=1, value=default_q)
        if oc4.button("🚀 Fire Order", type="primary", width="stretch"):
            ok, msg = scanner.place_dual_broker_order(broker_mode, shoonya_api, zerodha_api, ord_sym, ord_side, ord_qty)
            if ok:
                st.success(msg)
            else:
                st.error(msg)

for idx, note in enumerate(st.session_state.custom_notes):
    st.markdown(f"<div class='neon-card'><b>📌 Custom Section #{idx+1}:</b> {note}</div>", unsafe_allow_html=True)
# ==============================================================================
# 8. NSE LIVE MATCH: CHANGE IN OI + F&O GAINER / LOSER (CUSTOM FILTER + DATE)
# ==============================================================================
import requests
from datetime import datetime
import pytz

@st.cache_data(ttl=60)
def fetch_nse_live_match_data():
    # 1. Pehle scanner.py ka existing working function try karein
    if hasattr(scanner, "fetch_nse_oi_gainer_loser_match"):
        try:
            res = scanner.fetch_nse_oi_gainer_loser_match()
            if isinstance(res, tuple) and len(res) == 2 and not res[0].empty:
                return res[0], res[1]
            elif isinstance(res, pd.DataFrame) and not res.empty:
                return res, ""
        except Exception:
            pass

    # 2. Direct NSE OI Spurts + F&O Equity Quote API (Exact Price % ke liye)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.nseindia.com/market-data/oi-spurts"
    }
    session = requests.Session()
    session.get("https://www.nseindia.com", headers=headers, timeout=8)

    oi_res = session.get("https://www.nseindia.com/api/live-analysis-oi-spurts-underlyings", headers=headers, timeout=10).json()
    oi_list = oi_res.get("data", [])
    nse_ts = oi_res.get("timestamp", "")

    eq_res = session.get("https://www.nseindia.com/api/equity-stockIndices?index=SECURITIES%20IN%20F%26O", headers=headers, timeout=10).json()
    eq_data = eq_res.get("data", [])

    price_map = {}
    for item in eq_data:
        sym = item.get("symbol")
        if sym:
            price_map[sym] = {
                "LTP": float(item.get("lastPrice", 0)),
                "Price Chg %": float(item.get("pChange", 0))
            }

    rows = []
    for row in oi_list:
        sym = row.get("symbol")
        if not sym:
            continue
        oi_chg_pct = float(row.get("avgInOI", 0))
        chg_in_oi = int(row.get("changeInOI", 0))
        open_int = int(row.get("latestOI", 0))

        ltp = price_map.get(sym, {}).get("LTP", float(row.get("underlyingValue", 0)))
        price_chg_pct = price_map.get(sym, {}).get("Price Chg %", 0.0)

        if price_chg_pct > 0 and oi_chg_pct > 0:
            buildup = "Long Buildup"
        elif price_chg_pct < 0 and oi_chg_pct > 0:
            buildup = "Short Buildup"
        elif price_chg_pct > 0 and oi_chg_pct < 0:
            buildup = "Short Covering"
        else:
            buildup = "Long Unwinding"

        rows.append({
            "Symbol": sym,
            "Status": "GAINER" if price_chg_pct >= 0 else "LOSER",
            "LTP": ltp,
            "Price Chg %": round(price_chg_pct, 2),
            "OI Chg %": round(oi_chg_pct, 2),
            "Chg in OI": chg_in_oi,
            "Open Interest": open_int,
            "Buildup": buildup
        })

    return pd.DataFrame(rows), nse_ts

st.markdown("---")
st.markdown("### 🎯 NSE LIVE MATCH: CHANGE IN OI + F&O GAINER / LOSER")

try:
    raw_match_df, nse_data_time = fetch_nse_live_match_data()
except Exception as e:
    raw_match_df, nse_data_time = pd.DataFrame(), ""
if raw_match_df.empty and df is not None and not df.empty:
    raw_match_df = pd.DataFrame({
        "Symbol": df["Symbol"],
        "Status": df["Chg %"].apply(lambda x: "GAINER" if x >= 0 else "LOSER"),
        "LTP": df["LTP"],
        "Price Chg %": df["Chg %"],
        "OI Chg %": df["OI Chg %"] if "OI Chg %" in df.columns else 0.0,
        "Chg in OI": df["Chg in OI"] if "Chg in OI" in df.columns else 0,
        "Open Interest": df["Open Interest"] if "Open Interest" in df.columns else 0,
        "Buildup": df["Futures Signal"] if "Futures Signal" in df.columns else "-"
    })
    nse_data_time = "Primary Scanner Feed (Fallback)"
ist_str = datetime.now(pytz.timezone("Asia/Kolkata")).strftime("%d %b %Y (%a) | %I:%M:%S %p IST")
st.caption(f"📅 **NSE Feed Date & Time:** {nse_data_time if nse_data_time else ist_str}  |  **Checked At:** {ist_str}")

if not raw_match_df.empty:
    # Special List 1 ke automatic fallback ke liye session_state mein save karein
    st.session_state["nse_match_df"] = raw_match_df.copy()

    mc1, mc2, mc3 = st.columns([1.2, 1.2, 1])
    with mc1:
        min_oi_m = st.number_input("Minimum OI Change % (±):", 0.0, 100.0, 6.0, 0.5, key="match_oi_box")
    with mc2:
        min_pr_m = st.number_input("Minimum Price Change % (±):", 0.0, 20.0, 1.0, 0.5, key="match_pr_box")
    with mc3:
        st.write("")
        if st.button("🔄 Refresh NSE Live Match", key="btn_refresh_match"):
            fetch_nse_live_match_data.clear()
            st.rerun()

    filtered_match = raw_match_df[
        (raw_match_df["OI Chg %"].abs() >= min_oi_m) &
        (raw_match_df["Price Chg %"].abs() >= min_pr_m)
    ].sort_values(by="OI Chg %", ascending=False)

    g_cnt = int((filtered_match["Status"] == "GAINER").sum())
    l_cnt = int((filtered_match["Status"] == "LOSER").sum())
    st.info(f"**Total Matched Stocks (OI ≥ {min_oi_m}% & Price ≥ {min_pr_m}%): {len(filtered_match)} | GAINERS: {g_cnt} | LOSERS: {l_cnt}**")

    t_all, t_g, t_l = st.tabs([f"All Matched ({len(filtered_match)})", f"Only Gainers ({g_cnt})", f"Only Losers ({l_cnt})"])
    with t_all:
        st.dataframe(filtered_match, width="stretch", hide_index=True)
    with t_g:
        st.dataframe(filtered_match[filtered_match["Status"] == "GAINER"], width="stretch", hide_index=True)
    with t_l:
        st.dataframe(filtered_match[filtered_match["Status"] == "LOSER"], width="stretch", hide_index=True)
else:
    st.warning("⚠️ NSE Live Match feed load nahi ho paya—'Refresh NSE Live Match' dabayein.")
# --- AUTOMATIC REFRESH LOOP ---
if auto_refresh:
    time.sleep(refresh_sec)
    st.rerun()