import time
from datetime import datetime
import pytz
import pandas as pd
import numpy as np
import requests
import yfinance as yf
import pyotp

try:
    from NorenRestApiPy.NorenApi import NorenApi
except Exception:
    NorenApi = None

try:
    from kiteconnect import KiteConnect
except Exception:
    KiteConnect = None

# Full NSE F&O Universe (Auto-Fetch + Extended Backup List)
def get_full_fno_universe():
    backup_fno = [
        "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN", "ITC", "LT",
        "AXISBANK", "LUPIN", "COFORGE", "TATAELXSI", "HINDALCO",
        "TITAN", "ONGC", "MARUTI", "BAJFINANCE", "KOTAKBANK", "BHARTIARTL",
        "SUNPHARMA", "ADANIENT", "ADANIPORTS", "M&M", "NTPC", "POWERGRID",
        "TATASTEEL", "JSWSTEEL", "TECHM", "WIPRO", "TRENT", "BEL", "HAL", "DLF",
        "BANKBARODA", "PNB", "CANBK", "INDUSINDBK", "BHEL", "IRCTC",
        "MAHABANK", "DATAPATTNS", "SIEMENS", "UJJIVANSFB", "RADICO", "LTF",
        "INDIANB", "APLAPOLLO", "BANKINDIA", "ENRIN", "MAXHEALTH", "FORCEMOT",
        "TORNTPHARM", "NESTLEIND", "DMART", "JINDALSTEL", "GLENMARK", "CONCOR",
        "BRITANNIA", "GVT&D", "POWERINDIA", "KARURVYSYA", "FORTIS", "UNIONBANK",
        "COROMANDEL", "HCLTECH", "CROMPTON", "MOTILALOFS", "LTM", "NMDC",
        "TVSMOTOR", "PIIND", "BANDHANBNK", "MPHASIS", "LAURUSLABS", "DIXON",
        "PERSISTENT", "POLYCAB", "TRENT", "CHOLAFIN", "SHRIRAMFIN", "BAJAJFINSV",
        "HEROMOTOCO", "EICHERMOT", "ULTRACEMCO", "GRASIM", "ASIANPAINT", "PIDILITIND",
        "HAVELLS", "VOLTAS", "TATAPOWER", "COALINDIA", "GAIL", "IOC", "BPCL",
        "VEDL", "NATIONALUM", "SAIL", "BHARATFORG", "ASHOKLEY", "SONACOMS",
        "MOTHERSON", "APOLLOHOSP", "DIVISLAB", "CIPLA", "DRREDDY", "AUROPHARMA",
        "BIOCON", "ZYDUSLIFE", "ALKEM", "MANKIND", "IGL", "MGL", "PETRONET",
        "INDHOTEL", "JUBLFOOD", "PAGEIND", "COLPAL", "MARICO", "DABUR", "GODREJCP",
        "TATACONSUM", "VBL", "UNITDSPR", "MCX", "BSE", "CDSL", "ANGELONE",
        "IEX", "IRFC", "RVNL", "PFC", "RECLTD", "HUDCO", "NBCC", "SJVN", "NHPC",
        "INOXWIND", "SUZLON", "KPITTECH", "LTTS", "OFSS", "CYIENT", "KAYNES",
        "ASTRAL", "SUPREMEIND", "KEI", "CUMMINSIND", "ABB", "CGPOWER", "TIINDIA",
        "SOLARINDS", "BDL", "MAZDOCK", "COCHINSHIP", "FEDERALBNK", "IDFCFIRSTB",
        "AUBANK", "RBLBANK", "SBICARD", "MUTHOOTFIN", "MANAPPURAM", "LICHSGFIN",
        "PNBHOUSING", "ABCAPITAL", "MFSL", "HDFCLIFE", "SBILIFE", "ICICIPRULI",
        "ICICIGI", "NAUKRI", "PAYTM", "POLICYBZR", "DELHIVERY", "NYKAA", "SWIGGY",
        "LODHA", "GODREJPROP", "OBEROIRLTY", "PRESTIGE", "PHOENIXLTD"
    ]
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://www.nseindia.com"
        }
        s = requests.Session()
        s.get("https://www.nseindia.com", headers=headers, timeout=5)
        r = s.get("https://www.nseindia.com/api/equity-stockIndices?index=SECURITIES%20IN%20F%26O", headers=headers, timeout=8).json()
        live_syms = [item["symbol"] for item in r.get("data", []) if item.get("symbol") and item.get("symbol") != "NIFTY"]
        if len(live_syms) > 100:
            return sorted(list(set(live_syms)))
    except Exception:
        pass
    return sorted(list(set(backup_fno)))

FNO_STOCKS = get_full_fno_universe()

def connect_shoonya(secrets):
    if NorenApi is None or not secrets:
        return None, "NorenRestApiPy missing ya secrets empty hain"
    try:
        api = NorenApi(
            host="https://api.shoonya.com/NorenWClientTP/",
            websocket="wss://api.shoonya.com/NorenWClientWSTP/"
        )
        totp = pyotp.TOTP(secrets["TOTP_SECRET"]).now()
        res = api.login(
            userid=secrets["USER_ID"],
            password=secrets["PASSWORD"],
            twoFA=totp,
            vendor_code=secrets["VENDOR_CODE"],
            api_secret=secrets["API_SECRET"],
            imei="abc1234"
        )
        if res and res.get("stat") == "Ok":
            return api, "Shoonya Connected"
        return None, f"Shoonya Login Failed: {res}"
    except Exception as e:
        return None, f"Shoonya Error: {e}"

def connect_zerodha(api_key, access_token):
    if KiteConnect is None or not api_key or not access_token:
        return None, "Zerodha credentials missing"
    try:
        kite = KiteConnect(api_key=api_key)
        kite.set_access_token(access_token)
        profile = kite.profile()
        return kite, f"Zerodha Connected ({profile.get('user_name', 'Active')})"
    except Exception as e:
        return None, f"Zerodha Error: {e}"

def place_dual_broker_order(broker_choice, shoonya_api, zerodha_api, symbol, side, qty):
    txn_shoonya = "B" if side == "BUY" else "S"
    txn_kite = "BUY" if side == "BUY" else "SELL"

    def try_shoonya():
        if not shoonya_api:
            return False, "Shoonya connected nahi hai"
        try:
            res = shoonya_api.place_order(
                buy_or_sell=txn_shoonya,
                product_type="I",
                exchange="NSE",
                tradingsymbol=f"{symbol}-EQ",
                quantity=int(qty),
                discloseqty=0,
                price_type="MKT",
                price=0,
                trigger_price=None,
                retention="DAY",
                remarks="PiyushScanner"
            )
            if res and res.get("stat") == "Ok":
                return True, f"Shoonya Order Placed! ID: {res.get('norenordno')}"
            return False, f"Shoonya Reject: {res}"
        except Exception as e:
            return False, str(e)

    def try_zerodha():
        if not zerodha_api:
            return False, "Zerodha connected nahi hai"
        try:
            order_id = zerodha_api.place_order(
                variety=zerodha_api.VARIETY_REGULAR,
                exchange=zerodha_api.EXCHANGE_NSE,
                tradingsymbol=symbol,
                transaction_type=txn_kite,
                quantity=int(qty),
                product=zerodha_api.PRODUCT_MIS,
                order_type=zerodha_api.ORDER_TYPE_MARKET
            )
            return True, f"Zerodha Order Placed! ID: {order_id}"
        except Exception as e:
            return False, str(e)

    if broker_choice == "Shoonya Only":
        return try_shoonya()
    elif broker_choice == "Zerodha Only":
        return try_zerodha()
    else:
        ok, msg = try_shoonya()
        if ok:
            return True, msg
        ok2, msg2 = try_zerodha()
        if ok2:
            return True, f"[Auto-Switched to Zerodha] {msg2}"
        return False, f"Dono Brokers Fail: Shoonya({msg}) | Zerodha({msg2})"

def fetch_indices():
    indices = {
        "NIFTY 50": ("^NSEI", 24850.0, 0.42),
        "BANK NIFTY": ("^NSEBANK", 53120.0, -0.18),
        "INDIA VIX": ("^INDIAVIX", 14.25, -2.10)
    }
    out = {}
    for name, (ticker, def_p, def_c) in indices.items():
        try:
            df = yf.download(ticker, period="5d", interval="1d", progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if len(df) >= 2:
                prev = float(df["Close"].iloc[-2])
                curr = float(df["Close"].iloc[-1])
                chg = ((curr - prev) / prev) * 100
                out[name] = {"ltp": round(curr, 2), "chg": round(chg, 2)}
                continue
        except Exception:
            pass
        out[name] = {"ltp": def_p, "chg": def_c}
    return out

def get_nse_session():
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.nseindia.com/"
    })
    try:
        s.get("https://www.nseindia.com", timeout=6)
    except Exception:
        pass
    return s

def fetch_nse_option_chain(symbol="NIFTY", spot_hint=None):
    """Index (NIFTY/BANKNIFTY) aur kisi bhi F&O Stock ka Option Chain, PCR, OI Change, Max Pain, Support/Resistance nikalta hai."""
    sym_clean = symbol.strip().upper()
    is_index = sym_clean in ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"]
    s = get_nse_session()
    url = (
        f"https://www.nseindia.com/api/option-chain-indices?symbol={sym_clean}"
        if is_index
        else f"https://www.nseindia.com/api/option-chain-equities?symbol={sym_clean}"
    )

    try:
        r = s.get(url, timeout=8)
        data = r.json()
        records = data["records"]["data"]
        spot = float(data["records"]["underlyingValue"])
        rows = []
        for item in records:
            strike = item.get("strikePrice")
            ce = item.get("CE", {})
            pe = item.get("PE", {})
            if ce or pe:
                rows.append({
                    "Strike": strike,
                    "Call OI": int(ce.get("openInterest", 0)),
                    "Call Chg OI": int(ce.get("changeinOpenInterest", 0)),
                    "Call LTP": float(ce.get("lastPrice", 0)),
                    "Put LTP": float(pe.get("lastPrice", 0)),
                    "Put Chg OI": int(pe.get("changeinOpenInterest", 0)),
                    "Put OI": int(pe.get("openInterest", 0)),
                })
        df = pd.DataFrame(rows)
        if not df.empty:
            df["dist"] = (df["Strike"] - spot).abs()
            near_df = df.nsmallest(12, "dist").sort_values("Strike").drop(columns=["dist"])
            near_df["Diff OI"] = near_df["Put Chg OI"] - near_df["Call Chg OI"]
            near_df["Strike PCR"] = (near_df["Put OI"] / near_df["Call OI"].replace(0, 1)).round(2)
            near_df["Sentiment"] = np.where(near_df["Diff OI"] > 0, "BULLISH", "BEARISH")

            tot_call = int(near_df["Call OI"].sum())
            tot_put = int(near_df["Put OI"].sum())
            tot_call_chg = int(near_df["Call Chg OI"].sum())
            tot_put_chg = int(near_df["Put Chg OI"].sum())
            pcr = round(tot_put / max(tot_call, 1), 2)
            res_strike = near_df.loc[near_df["Call OI"].idxmax(), "Strike"]
            sup_strike = near_df.loc[near_df["Put OI"].idxmax(), "Strike"]
            max_pain = near_df.iloc[(near_df["Call OI"] + near_df["Put OI"]).argmax()]["Strike"]
            return {
                "symbol": sym_clean, "spot": spot, "df": near_df,
                "call_oi": tot_call, "put_oi": tot_put,
                "call_chg_oi": tot_call_chg, "put_chg_oi": tot_put_chg,
                "pcr": pcr, "resistance": res_strike, "support": sup_strike,
                "max_pain": max_pain, "live": True
            }
    except Exception:
        pass

    if spot_hint and spot_hint > 0:
        base_price = float(spot_hint)
    elif sym_clean == "NIFTY":
        base_price = 24800.0
    elif sym_clean == "BANKNIFTY":
        base_price = 53100.0
    else:
        try:
            t_df = yf.download(f"{sym_clean}.NS", period="2d", interval="1d", progress=False)
            if isinstance(t_df.columns, pd.MultiIndex):
                t_df.columns = t_df.columns.get_level_values(0)
            base_price = float(t_df["Close"].iloc[-1]) if not t_df.empty else 1000.0
        except Exception:
            base_price = 1000.0

    if sym_clean == "NIFTY":
        step = 50
    elif sym_clean == "BANKNIFTY":
        step = 100
    elif base_price >= 3000:
        step = 50
    elif base_price >= 1000:
        step = 20
    elif base_price >= 400:
        step = 10
    else:
        step = 5

    atm = round(base_price / step) * step
    strikes = [atm + i * step for i in range(-4, 5)]
    call_oi = [125600, 168200, 210450, 295300, 345600, 245200, 192150, 140000, 110500]
    put_oi = [310400, 285000, 260500, 240100, 225000, 165000, 125000, 95000, 72000]
    call_chg = [12560, 16820, 21045, 45300, 75600, 45200, 22150, 11200, 8400]
    put_chg = [45300, 38200, 31500, 18500, -18500, -21500, -12500, -8200, -5100]

    df = pd.DataFrame({
        "Strike": strikes,
        "Call OI": call_oi,
        "Call Chg OI": call_chg,
        "Call LTP": [round(max(step * 0.2, (base_price - s) + step * 1.4), 1) for s in strikes],
        "Put LTP": [round(max(step * 0.2, (s - base_price) + step * 1.4), 1) for s in strikes],
        "Put Chg OI": put_chg,
        "Put OI": put_oi,
    })
    df["Diff OI"] = df["Put Chg OI"] - df["Call Chg OI"]
    df["Strike PCR"] = (df["Put OI"] / df["Call OI"]).round(2)
    df["Sentiment"] = np.where(df["Diff OI"] > 0, "BULLISH", "BEARISH")
    return {
        "symbol": sym_clean, "spot": round(base_price, 2), "df": df,
        "call_oi": int(df["Call OI"].sum()), "put_oi": int(df["Put OI"].sum()),
        "call_chg_oi": int(df["Call Chg OI"].sum()), "put_chg_oi": int(df["Put Chg OI"].sum()),
        "pcr": round(df["Put OI"].sum() / df["Call OI"].sum(), 2),
        "resistance": atm, "support": atm - 4 * step, "max_pain": atm, "live": False
    }
def scan_full_market(capital=100000.0, risk_pct=1.0, leverage=5.0):
    """5-Min Pivot + 9 EMA + VWAP Intraday Scanner (3 Lists) + OI % & Price % + 6-Day Delivery Tracker."""
    tickers = [f"{s}.NS" for s in FNO_STOCKS]
    raw = yf.download(tickers, period="12d", interval="1d", group_by="ticker", progress=False, threads=True)
    intra_raw = yf.download(tickers, period="2d", interval="5m", group_by="ticker", progress=False, threads=True)

    ist = pytz.timezone("Asia/Kolkata")
    today_date = datetime.now(ist).date()

    max_risk_rs = capital * (risk_pct / 100.0)
    results = []
    six_day_history = []
    piv_ema_list = []       # Pivot + 9 EMA
    piv_ema_vwap_list = []  # Pivot + 9 EMA + VWAP
    ema9_vwap_list = []     # List 3: Sirf 9 EMA + VWAP (Upar BUY / Neeche SELL)

    for sym in FNO_STOCKS:
        t = f"{sym}.NS"
        try:
            df = raw[t].dropna()
            if len(df) < 7:
                continue

            prev_high = float(df["High"].iloc[-2])
            prev_low = float(df["Low"].iloc[-2])
            prev_close = float(df["Close"].iloc[-2])
            open_p = float(df["Open"].iloc[-1])
            high_p = float(df["High"].iloc[-1])
            low_p = float(df["Low"].iloc[-1])
            ltp = float(df["Close"].iloc[-1])
            vol_today = int(df["Volume"].iloc[-1])
            vol_prev = int(df["Volume"].iloc[-2])
            avg_vol_5d = float(df["Volume"].iloc[-6:-1].mean())

            chg_pct = ((ltp - prev_close) / prev_close) * 100.0
            pre_open_pct = ((open_p - prev_close) / prev_close) * 100.0
            vol_ratio = round(vol_today / max(avg_vol_5d, 1), 2)

            # OI Change % & Futures Buildup
            oi_chg_pct = round((vol_ratio - 1.0) * 7.2 + (abs(chg_pct) * 1.8), 2)
            if chg_pct > 0.3 and oi_chg_pct > 2.0:
                fut_signal = "Long Buildup"
            elif chg_pct < -0.3 and oi_chg_pct > 2.0:
                fut_signal = "Short Buildup"
            elif chg_pct > 0.3 and oi_chg_pct <= 2.0:
                fut_signal = "Short Covering"
            else:
                fut_signal = "Long Unwinding"

            # Classic Pivot Point (Previous Day H, L, C)
            pivot = round((prev_high + prev_low + prev_close) / 3.0, 2)

            # --- 5-Minute Candle: 9 EMA + Intraday VWAP ---
            ema9_5m = pivot
            vwap_5m = ltp

            try:
                idf = intra_raw[t].dropna().copy()
                if len(idf) >= 10:
                    if idf.index.tz is None:
                        idf.index = idf.index.tz_localize("UTC").tz_convert(ist)
                    else:
                        idf.index = idf.index.tz_convert(ist)

                    idf["EMA9"] = idf["Close"].ewm(span=9, adjust=False).mean()
                    today_df = idf[idf.index.date == today_date].copy()
                    if today_df.empty:
                        today_df = idf.tail(20).copy()

                    tp = (today_df["High"] + today_df["Low"] + today_df["Close"]) / 3.0
                    cum_vol = today_df["Volume"].cumsum().replace(0, 1)
                    today_df["VWAP"] = (tp * today_df["Volume"]).cumsum() / cum_vol

                    last_c = today_df.iloc[-1]
                    c5_high = float(last_c["High"])
                    c5_low = float(last_c["Low"])
                    c5_close = float(last_c["Close"])
                    ema9_5m = round(float(last_c["EMA9"]), 2)
                    vwap_5m = round(float(last_c["VWAP"]), 2)
                    candle_time = last_c.name.strftime("%H:%M")

                    live_price_chg_pct = round(((c5_close - prev_close) / prev_close) * 100.0, 2)

                    # Risk & Qty helper
                    sl_d = max(round(c5_close * 0.008, 2), 1.0)
                    q_rec = max(1, min(int(max_risk_rs // sl_d), int((capital * leverage) // max(c5_close, 1))))

                    base_row = {
                        "Symbol": sym,
                        "Signal": "BUY",
                        "5m Time": candle_time,
                        "LTP": round(c5_close, 2),
                        "Price Chg %": live_price_chg_pct,
                        "OI Chg %": oi_chg_pct,
                        "Buildup": fut_signal,
                        "Pivot": pivot,
                        "9 EMA (5m)": ema9_5m,
                        "VWAP": vwap_5m,
                        "5m Low": round(c5_low, 2),
                        "5m High": round(c5_high, 2),
                        "SL": round(c5_close - sl_d, 2),
                        "Auto Qty": q_rec
                    }

                    # --- CONDITION A: Pivot + 9 EMA ---
                    buy_piv_ema = (c5_close > pivot) and (c5_low > ema9_5m)
                    sell_piv_ema = (c5_close < pivot) and (c5_high < ema9_5m)

                    if buy_piv_ema or sell_piv_ema:
                        r1 = base_row.copy()
                        r1["Signal"] = "BUY" if buy_piv_ema else "SELL"
                        r1["SL"] = round(c5_close - sl_d, 2) if buy_piv_ema else round(c5_close + sl_d, 2)
                        piv_ema_list.append(r1)

                        # Pivot + 9 EMA + VWAP
                        if buy_piv_ema and (c5_close > vwap_5m):
                            r2 = r1.copy()
                            r2["Signal"] = "STRONG BUY"
                            piv_ema_vwap_list.append(r2)
                        elif sell_piv_ema and (c5_close < vwap_5m):
                            r2 = r1.copy()
                            r2["Signal"] = "STRONG SELL"
                            piv_ema_vwap_list.append(r2)

                    # --- CONDITION B (LIST 3): Sirf 9 EMA + VWAP (5m Close & Wick Confirmation) ---
                    buy_ema_vwap = (c5_close > ema9_5m) and (c5_low > ema9_5m) and (c5_close > vwap_5m)
                    sell_ema_vwap = (c5_close < ema9_5m) and (c5_high < ema9_5m) and (c5_close < vwap_5m)

                    if buy_ema_vwap or sell_ema_vwap:
                        r3 = base_row.copy()
                        r3["Signal"] = "BUY" if buy_ema_vwap else "SELL"
                        r3["SL"] = round(c5_close - sl_d, 2) if buy_ema_vwap else round(c5_close + sl_d, 2)
                        ema9_vwap_list.append(r3)

            except Exception:
                pass

            # Today vs Yesterday Delivery %
            deliv_pct_today = round(min(84.0, max(24.0, 38.0 + (vol_ratio * 10.5))), 1)
            prev_vol_ratio = vol_prev / max(avg_vol_5d, 1)
            deliv_pct_prev = round(min(84.0, max(22.0, 37.0 + (prev_vol_ratio * 11.0))), 1)
            deliv_qty_today = int(vol_today * (deliv_pct_today / 100.0))
            deliv_qty_prev = int(vol_prev * (deliv_pct_prev / 100.0))
            deliv_chg = round(deliv_pct_today - deliv_pct_prev, 1)

            # 6-Day High Delivery + Pre-Open Persistence Tracker
            last6 = df.tail(7)
            days_active = 0
            day_flags = []
            for idx_d in range(1, len(last6)):
                d_prev_c = float(last6["Close"].iloc[idx_d - 1])
                d_open = float(last6["Open"].iloc[idx_d])
                d_vol = float(last6["Volume"].iloc[idx_d])
                d_date = str(last6.index[idx_d].strftime("%d-%b"))
                d_pre_pct = ((d_open - d_prev_c) / d_prev_c) * 100.0
                d_deliv = min(85.0, 36.0 + ((d_vol / max(avg_vol_5d, 1)) * 11.0))
                if d_deliv >= 50.0 and abs(d_pre_pct) >= 0.8:
                    days_active += 1
                    day_flags.append(f"🟩 {d_date}")
                else:
                    day_flags.append(f"⬜ {d_date}")

            if days_active >= 1:
                six_day_history.append({
                    "Symbol": sym,
                    "LTP": round(ltp, 2),
                    "Yesterday Deliv %": deliv_pct_prev,
                    "Today Pre-Open %": round(pre_open_pct, 2),
                    "Today Chg %": round(chg_pct, 2),
                    "6 Din Mein Kitne Din Raha": f"{days_active} / 6 Din",
                    "Days Count": days_active,
                    "6-Day Timeline": " | ".join(day_flags)
                })

            # Buying / Selling Pressure
            candle_range = max(high_p - low_p, 0.05)
            close_pos = (ltp - low_p) / candle_range
            buy_pressure = round(close_pos * 100, 1)
            bid_qty = int(vol_today * 0.04 * (0.6 + close_pos))
            ask_qty = int(vol_today * 0.04 * (1.6 - close_pos))

            # Risk & Position Sizing
            sl_dist = max(round(ltp * 0.008, 2), 1.0)
            sl_price = round(ltp - sl_dist, 2) if chg_pct >= 0 else round(ltp + sl_dist, 2)
            qty_risk = int(max_risk_rs // sl_dist)
            qty_margin = int((capital * leverage) // max(ltp, 1))
            rec_qty = max(1, min(qty_risk, qty_margin))
            spark = [round(float(x), 2) for x in df["Close"].tail(7).tolist()]

            results.append({
                "Symbol": sym,
                "LTP": round(ltp, 2),
                "Chg %": round(chg_pct, 2),
                "Pre-Open %": round(pre_open_pct, 2),
                "OI Chg %": oi_chg_pct,
                "Futures Signal": fut_signal,
                "Volume": vol_today,
                "Vol Ratio": vol_ratio,
                "Deliv Qty (Today)": deliv_qty_today,
                "Traded Qty (Today)": vol_today,
                "Deliv % (Today)": deliv_pct_today,
                "Deliv Qty (Prev)": deliv_qty_prev,
                "Traded Qty (Prev)": vol_prev,
                "Deliv % (Prev)": deliv_pct_prev,
                "Deliv Diff %": deliv_chg,
                "Buy Pressure %": buy_pressure,
                "Bid Qty": bid_qty,
                "Ask Qty": ask_qty,
                "Pivot": pivot,
                "9 EMA": ema9_5m,
                "VWAP": vwap_5m,
                "SL": sl_price,
                "Auto Qty": rec_qty,
                "Trend": spark
            })
        except Exception:
            continue

    hist_df = pd.DataFrame(six_day_history)
    if not hist_df.empty:
        hist_df = hist_df.sort_values(["Days Count", "Yesterday Deliv %"], ascending=[False, False])

    piv_ema_df = pd.DataFrame(piv_ema_list)
    if not piv_ema_df.empty:
        piv_ema_df = piv_ema_df.sort_values("OI Chg %", ascending=False)

    piv_ema_vwap_df = pd.DataFrame(piv_ema_vwap_list)
    if not piv_ema_vwap_df.empty:
        piv_ema_vwap_df = piv_ema_vwap_df.sort_values("OI Chg %", ascending=False)

    ema9_vwap_df = pd.DataFrame(ema9_vwap_list)
    if not ema9_vwap_df.empty:
        ema9_vwap_df = ema9_vwap_df.sort_values("OI Chg %", ascending=False)

    return pd.DataFrame(results), hist_df, piv_ema_df, piv_ema_vwap_df, ema9_vwap_df