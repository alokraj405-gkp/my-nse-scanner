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

def find_secret(possible_keys):
    # टॉप-लेवल और नेस्टेड दोनों तरह के Secrets चेक करता है
    for k in possible_keys:
        if k in st.secrets:
            return st.secrets[k]
    for section in st.secrets.values():
        if isinstance(section, dict) or hasattr(section, "get"):
            for k in possible_keys:
                if k in section:
                    return section[k]
    return ""

def connect_shoonya(user_id, password, totp_key, vc, api_key, imei="abc1234"):
    try:
        api = ShoonyaApiPy()
        totp = pyotp.TOTP(totp_key.strip()).now()
        ret = api.login(
            userid=user_id.strip(),
            password=password.strip(),
            twoFA=totp,
            vendor_code=vc.strip(),
            api_secret=api_key.strip(),
            imei=imei.strip()
        )
        if ret and ret.get('stat') == 'Ok':
            return api, "Connected"
        return None, f"Login Failed: {ret}"
    except Exception as e:
        return None, f"Error: {str(e)}"

# पहले Secrets से ऑटो-कनेक्ट करने की कोशिश करें
if 'api' not in st.session_state:
    s_uid = find_secret(["USER_ID", "user_id", "UID", "uid", "SHOONYA_USER"])
    s_pwd = find_secret(["PASSWORD", "password", "PWD", "pwd", "SHOONYA_PASS"])
    s_totp = find_secret(["TOTP_KEY", "totp_key", "TOTP", "totp", "FACTOR2", "factor2"])
    s_vc = find_secret(["VC", "vc", "VENDOR_CODE", "vendor_code"])
    s_api = find_secret(["API_KEY", "api_key", "API_SECRET", "api_secret", "SECRET_KEY"])
    s_imei = find_secret(["IMEI", "imei"]) or "abc1234"

    if all([s_uid, s_pwd, s_totp, s_vc, s_api]):
        api_obj, msg = connect_shoonya(s_uid, s_pwd, s_totp, s_vc, s_api, s_imei)
        if api_obj:
            st.session_state['api'] = api_obj
            st.session_state['status_msg'] = "Connected via Secrets"

tab_home, tab_market = st.tabs(["HOME", "MARKET DATA"])

with tab_home:
    st.subheader("Welcome to Piyush Trading")
    
    if 'api' in st.session_state and st.session_state['api'] is not None:
        st.success("✅ Shoonya API Connected Successfully (Live F&O Feed Active)")
    else:
        st.warning("Shoonya API कनेक्ट नहीं है। नीचे अपनी डिटेल्स भरकर कनेक्ट करें:")
        with st.form("shoonya_login_form"):
            c1, c2 = st.columns(2)
            with c1:
                uid_in = st.text_input("User ID (जैसे FA12345)")
                pwd_in = st.text_input("Password", type="password")
                totp_in = st.text_input("TOTP Secret Key (6 अंकों का OTP नहीं, लंबी Key डालें)")
            with c2:
                vc_in = st.text_input("Vendor Code (जैसे FA12345_U)")
                api_in = st.text_input("API Secret Key", type="password")
                imei_in = st.text_input("IMEI", value="abc1234")
            
            submit = st.form_submit_button("🔌 Connect Shoonya API")
            if submit:
                if all([uid_in, pwd_in, totp_in, vc_in, api_in]):
                    api_obj, msg = connect_shoonya(uid_in, pwd_in, totp_in, vc_in, api_in, imei_in)
                    if api_obj:
                        st.session_state['api'] = api_obj
                        st.rerun()
                    else:
                        st.error(msg)
                else:
                    st.error("कृपया सभी बॉक्स भरें।")

with tab_market:
    col_btn, col_info = st.columns([1, 4])
    with col_btn:
        refresh = st.button("🔄 Refresh Live Data", use_container_width=True)
    with col_info:
        st.caption("सभी फ़िल्टर केवल सक्रिय NSE F&O Securities पर लागू हैं।")

    api = st.session_state.get('api')
    if not api:
        st.warning("डेटा देखने के लिए पहले HOME टैब में जाकर Shoonya API कनेक्ट करें।")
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
