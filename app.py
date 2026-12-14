import streamlit as st
import pyotp
from scanner import ShoonyaApiPy, fetch_piyush_trading_data

st.set_page_config(page_title="Piyush Trading", layout="wide")

# कस्टम स्टाइलिंग (ताकि टैब और कार्ड साफ दिखें)
st.markdown("""
    <style>
    .main-title { font-size: 32px; font-weight: 800; color: #1E88E5; margin-bottom: 0px; }
    .sub-title { font-size: 14px; color: #888; margin-bottom: 20px; }
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">Piyush Trading</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">NSE F&O Live Market Scanner & Open Interest Dashboard</div>', unsafe_allow_html=True)

# Shoonya API ऑटो-लॉगिन (Streamlit Secrets से)
@st.cache_resource
def init_shoonya():
    api = ShoonyaApiPy()
    totp = pyotp.TOTP(st.secrets["TOTP_KEY"]).now()
    ret = api.login(
        userid=st.secrets["USER_ID"],
        password=st.secrets["PASSWORD"],
        twoFA=totp,
        vendor_code=st.secrets["VC"],
        api_secret=st.secrets["API_KEY"],
        imei=st.secrets["IMEI"]
    )
    if ret and ret.get('stat') == 'Ok':
        return api
    return None

api = init_shoonya()

# मुख्य नेविगेशन: HOME और MARKET DATA
tab_home, tab_market = st.tabs(["HOME", "MARKET DATA"])

with tab_home:
    st.subheader("Welcome to Piyush Trading")
    if api:
        st.success("Shoonya API Connected Successfully (Live F&O Feed Active)")
    else:
        st.error("Shoonya API Login Failed. कृपया Streamlit Secrets चेक करें।")
    
    st.info("लाइव स्कैनर देखने के लिए ऊपर 'MARKET DATA' टैब पर क्लिक करें।")

with tab_market:
    col_btn, col_info = st.columns([1, 4])
    with col_btn:
        refresh = st.button("🔄 Refresh Live Data", use_container_width=True)
    with col_info:
        st.caption("सभी फ़िल्टर केवल सक्रिय NSE F&O Securities पर लागू हैं।")

    if not api:
        st.warning("डेटा लोड करने के लिए API कनेक्शन आवश्यक है।")
    else:
        if refresh or 'market_data' not in st.session_state:
            with st.spinner("NSE F&O और Derivatives OI डेटा स्कैन हो रहा है..."):
                st.session_state['market_data'] = fetch_piyush_trading_data(api)

        data = st.session_state.get('market_data', {})

        if data:
            # 1. Pre-Open Market (Securities in F&O)
            st.markdown("### 1. Pre-Open Market — Securities in F&O")
            b = data['breadth']
            c1, c2, c3 = st.columns(3)
            c1.metric("Advances (F&O)", b['Advances'])
            c2.metric("Declines (F&O)", b['Declines'])
            c3.metric("Unchanged (F&O)", b['Unchanged'])

            st.divider()

            # 5. High-Conviction Overlap (सबसे ऊपर ताकि तुरंत ट्रेड दिखे)
            st.markdown("### 5. Top 20 Gainers/Losers + >7% Change in Open Interest (High Conviction)")
            ov_col1, ov_col2 = st.columns(2)
            with ov_col1:
                st.success("🟢 Overlap Gainers (Top 20 + >7% OI)")
                st.dataframe(data['overlap_gainers'], use_container_width=True, hide_index=True)
            with ov_col2:
                st.error("🔴 Overlap Losers (Top 20 + >7% OI)")
                st.dataframe(data['overlap_losers'], use_container_width=True, hide_index=True)

            st.divider()

            # 2. Top 20 Gainers / Losers (F&O Securities)
            st.markdown("### 2. Top 20 Gainers / Losers (F&O Securities)")
            g_col, l_col = st.columns(2)
            with g_col:
                st.markdown("**Top 20 F&O Gainers**")
                st.dataframe(data['top_20_gainers'], use_container_width=True, hide_index=True)
            with l_col:
                st.markdown("**Top 20 F&O Losers**")
                st.dataframe(data['top_20_losers'], use_container_width=True, hide_index=True)

            st.divider()

            # 3. Pre-Open Order Collection Closed (±1.5% से ऊपर/नीचे)
            st.markdown("### 3. Pre-Open Order Collection Closed (+1.5% से ऊपर या -1.5% से नीचे)")
            st.dataframe(data['pre_open_movers'], use_container_width=True, hide_index=True)

            st.divider()

            # 4. Derivatives Market Change in Open Interest (> 7% से ऊपर)
            st.markdown("### 4. Derivatives Market — Change in Open Interest (> 7% से ऊपर)")
            st.dataframe(data['high_oi'], use_container_width=True, hide_index=True)
