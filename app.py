import streamlit as st
import pyotp
from scanner import ShoonyaApiPy, fetch_piyush_trading_data

st.set_page_config(page_title="Piyush Trading", layout="wide")

st.markdown("""
    <style>
    .main-title { font-size: 32px; font-weight: 800; color: #1E88E5; margin-bottom: 0px; }
    .sub-title { font-size: 14px; color: #888; margin-bottom: 20px; }
    </style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">Piyush Trading</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">NSE F&O Live Market Scanner & Open Interest Dashboard</div>', unsafe_allow_html=True)

def get_secret(key):
    return st.secrets.get(key) or st.secrets.get(key.lower())

@st.cache_resource
def init_shoonya():
    user_id = get_secret("USER_ID") or get_secret("UID")
    password = get_secret("PASSWORD") or get_secret("PWD")
    totp_key = get_secret("TOTP_KEY") or get_secret("TOTP") or get_secret("FACTOR2")
    vc = get_secret("VC")
    api_key = get_secret("API_KEY") or get_secret("API_SECRET")
    imei = get_secret("IMEI") or "abc1234"

    if not all([user_id, password, totp_key, vc, api_key]):
        return None, "Streamlit Secrets में Shoonya API की डिटेल्स (USER_ID, PASSWORD, TOTP_KEY, VC, API_KEY) अधूरी हैं।"

    try:
        api = ShoonyaApiPy()
        totp = pyotp.TOTP(totp_key).now()
        ret = api.login(
            userid=user_id,
            password=password,
            twoFA=totp,
            vendor_code=vc,
            api_secret=api_key,
            imei=imei
        )
        if ret and ret.get('stat') == 'Ok':
            return api, "Connected"
        return None, f"Login Failed: {ret}"
    except Exception as e:
        return None, f"Error: {str(e)}"

api, status_msg = init_shoonya()

tab_home, tab_market = st.tabs(["HOME", "MARKET DATA"])

with tab_home:
    st.subheader("Welcome to Piyush Trading")
    if api:
        st.success("Shoonya API Connected Successfully (Live F&O Feed Active)")
    else:
        st.error(status_msg)
        st.info("Manage app > Settings > Secrets में जाकर अपनी Shoonya API डिटेल्स सेव करें।")

with tab_market:
    col_btn, col_info = st.columns([1, 4])
    with col_btn:
        refresh = st.button("🔄 Refresh Live Data", use_container_width=True)
    with col_info:
        st.caption("सभी फ़िल्टर केवल सक्रिय NSE F&O Securities पर लागू हैं।")

    if not api:
        st.warning("डेटा लोड करने के लिए पहले Shoonya API कनेक्ट करें (HOME टैब देखें)।")
    else:
        if refresh or 'market_data' not in st.session_state:
            with st.spinner("NSE F&O और Derivatives OI डेटा स्कैन हो रहा है..."):
                st.session_state['market_data'] = fetch_piyush_trading_data(api)

        data = st.session_state.get('market_data', {})

        if data:
            st.markdown("### 1. Pre-Open Market — Securities in F&O")
            b = data['breadth']
            c1, c2, c3 = st.columns(3)
            c1.metric("Advances (F&O)", b['Advances'])
            c2.metric("Declines (F&O)", b['Declines'])
            c3.metric("Unchanged (F&O)", b['Unchanged'])

            st.divider()

            st.markdown("### 5. Top 20 Gainers/Losers + >7% Change in Open Interest (High Conviction)")
            ov_col1, ov_col2 = st.columns(2)
            with ov_col1:
                st.success("🟢 Overlap Gainers (Top 20 + >7% OI)")
                st.dataframe(data['overlap_gainers'], use_container_width=True, hide_index=True)
            with ov_col2:
                st.error("🔴 Overlap Losers (Top 20 + >7% OI)")
                st.dataframe(data['overlap_losers'], use_container_width=True, hide_index=True)

            st.divider()

            st.markdown("### 2. Top 20 Gainers / Losers (F&O Securities)")
            g_col, l_col = st.columns(2)
            with g_col:
                st.markdown("**Top 20 F&O Gainers**")
                st.dataframe(data['top_20_gainers'], use_container_width=True, hide_index=True)
            with l_col:
                st.markdown("**Top 20 F&O Losers**")
                st.dataframe(data['top_20_losers'], use_container_width=True, hide_index=True)

            st.divider()

            st.markdown("### 3. Pre-Open Order Collection Closed (+1.5% से ऊपर या -1.5% से नीचे)")
            st.dataframe(data['pre_open_movers'], use_container_width=True, hide_index=True)

            st.divider()

            st.markdown("### 4. Derivatives Market — Change in Open Interest (> 7% से ऊपर)")
            st.dataframe(data['high_oi'], use_container_width=True, hide_index=True)
