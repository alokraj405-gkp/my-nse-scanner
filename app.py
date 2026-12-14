import time
from datetime import datetime
import streamlit as st
import pandas as pd
import scanner

st.set_page_config(page_title="Piyush Pro NSE Scanner", page_icon="📈", layout="wide")

# --- PRIVATE PASSWORD PROTECTION ---
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown("## 🔒 Private Trading & Scanner Portal")
    pwd = st.text_input("Apna Personal Password Daalein:", type="password")
    if st.button("Unlock Website"):
        if pwd == "Piyush@2026":
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("❌ Galat Password!")
    st.stop()

# Custom Lists Storage in Session
if "custom_lists" not in st.session_state:
    st.session_state.custom_lists = []

# --- TOP HEADER & LIVE CLOCK ---
col_head1, col_head2 = st.columns([3, 1.2])
col_head1.title("📈 Pro NSE F&O Multi-List Scanner & Position Sizer")
col_head2.metric("🕒 Current IST Time", datetime.now().strftime("%H:%M:%S"))

# --- SIDEBAR: CAPITAL, RISK & CUSTOM LIST BUILDER ---
st.sidebar.header("💰 Capital & Risk Calculator")
total_capital = st.sidebar.number_input("Total Capital (₹)", min_value=5000, value=50000, step=5000)
risk_pct = st.sidebar.number_input("Max Risk Per Trade (%)", min_value=0.25, max_value=5.0, value=1.0, step=0.25)
leverage = st.sidebar.selectbox("Margin / Leverage", [1.0, 5.0], index=1, format_func=lambda x: "5x Intraday (MIS)" if x == 5.0 else "1x Delivery (CNC)")
timeframe = st.sidebar.selectbox("Candle Timeframe", ["2m", "5m", "15m"], index=1)

st.sidebar.info(f"🛡️ Per-Trade Max Loss Limit: *₹{round(total_capital * risk_pct / 100, 2)}*")

st.sidebar.divider()
st.sidebar.header("➕ Nayi Custom List Banayein (10+)")
with st.sidebar.expander("Create Custom Strategy List"):
    c_name = st.text_input("List Ka Naam", placeholder="e.g. 10AM Super Breakout")
    c_time = st.text_input("Active Time Window", value="09:45–11:30")
    c_move = st.number_input("Min Price Move (%)", min_value=0.0, value=2.0, step=0.5)
    c_vwap = st.selectbox("VWAP Condition", ["Above VWAP", "Below VWAP", "Any"])
    c_side = st.selectbox("Trade Direction", ["Buy", "Sell"])
    if st.button("Add List to Dashboard"):
        if c_name.strip():
            st.session_state.custom_lists.append({
                "name": c_name.strip(),
                "time_window": c_time,
                "min_move_pct": c_move,
                "vwap_cond": c_vwap,
                "side": c_side
            })
            st.success(f"✅ '{c_name}' jod di gayi!")

st.sidebar.divider()
auto_refresh = st.sidebar.toggle("🔄 Auto-Scan Har 60 Second", value=False)
use_shoonya_order = st.sidebar.toggle("⚡ Enable Live Shoonya Orders", value=False)

# --- SCAN EXECUTION ---
scan_clicked = st.button("🚀 Scan All 12+ Lists Now", type="primary")

if scan_clicked or auto_refresh:
    with st.spinner("NSE Pre-Open, OI Spurts, Pivots aur Technical Lists scan ho rahi hain..."):
        all_lists = scanner.run_all_12_scanners(
            interval=timeframe,
            capital=total_capital,
            risk_pct=risk_pct,
            leverage=leverage,
            custom_rules=st.session_state.custom_lists
        )
        api = scanner.get_api() if use_shoonya_order else None

    # Summary Metrics Bar
    total_matches = sum(len(v) for v in all_lists.values())
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Active Lists", len(all_lists))
    m2.metric("Total Stocks Shortlisted", total_matches)
    m3.metric("Common Pre-Open + OI Gainers", len(all_lists["01. Pre-Open + OI Common Gainers (09:08–09:45)"]))
    m4.metric("Common Pre-Open + OI Losers", len(all_lists["02. Pre-Open + OI Common Losers (09:08–09:45)"]))

    st.divider()

    # View Mode: Dropdown ya All Lists Accordion
    view_mode = st.radio("Display Mode Chunein:", ["📋 Sabhi Lists Ek Saath Dekhein (Expandable)", "🗂️ Ek-Ek List Chunein (Dropdown)"], horizontal=True)

    if view_mode == "🗂️ Ek-Ek List Chunein (Dropdown)":
        selected_list = st.selectbox("List Chunein:", list(all_lists.keys()))
        items_to_show = {selected_list: all_lists[selected_list]}
    else:
        items_to_show = all_lists

    for list_name, stocks in items_to_show.items():
        with st.expander(f"{list_name} — [{len(stocks)} Stocks]", expanded=(len(stocks) > 0)):
            if not stocks:
                st.caption("Is time window / filter mein abhi koi stock match nahi hua.")
            else:
                df_disp = pd.DataFrame(stocks)[["Symbol", "Side", "Entry", "SL", "Risk_Per_Share", "Qty", "Max_Loss", "Capital_Needed", "Setup"]]
                df_disp.columns = ["Stock", "Buy/Sell", "Entry (₹)", "Stop Loss (₹)", "Risk/Share (₹)", "Exact Qty", "Max Loss (₹)", "Margin Required (₹)", "Trigger Details"]
                st.dataframe(df_disp, use_container_width=True, hide_index=True)

                for item in stocks:
                    act = "Buy" if item["Side"] == "B" else "Sell"
                    c1, c2 = st.columns([4.5, 1.5])
                    c1.write(f"*{item['Symbol']}* → {act} *{item['Qty']} Qty* @ *₹{item['Entry']}* | SL: *₹{item['SL']}* | Capital: ₹{item['Capital_Needed']}")
                    if c2.button(f"{act} {item['Qty']} Qty", key=f"{list_name}_{item['Symbol']}"):
                        if api:
                            res = scanner.place_auto_order(api, item['Symbol'], side=item['Side'], qty=item['Qty'])
                            st.toast(f"✅ Shoonya Order Sent: {res}")
                        else:
                            st.toast(f"📋 Ready: {act} {item['Qty']} {item['Symbol']} @ ₹{item['Entry']} (SL ₹{item['SL']})")

    if auto_refresh:
        time.sleep(60)
        st.rerun()