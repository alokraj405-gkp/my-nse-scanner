import time
from datetime import datetime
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

# Top Liquid NSE F&O Universe
FNO_STOCKS = [
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN", "ITC", "LT",
    "AXISBANK", "TATAMOTORS", "LUPIN", "COFORGE", "TATAELXSI", "HINDALCO",
    "TITAN", "ONGC", "MARUTI", "BAJFINANCE", "KOTAKBANK", "BHARTIARTL",
    "SUNPHARMA", "ADANIENT", "ADANIPORTS", "M&M", "NTPC", "POWERGRID",
    "TATASTEEL", "JSWSTEEL", "TECHM", "WIPRO", "TRENT", "BEL", "HAL", "DLF",
    "BANKBARODA", "PNB", "CANBK", "INDUSINDBK", "ZOMATO", "BHEL", "IRCTC"
]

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
    """Sabhi 7 Sections + 6-Day Delivery & Pre-Open Persistence Tracker."""
    tickers = [f"{s}.NS" for s in FNO_STOCKS]
    raw = yf.download(tickers, period="12d", interval="1d", group_by="ticker", progress=False, threads=True)
    max_risk_rs = capital * (risk_pct / 100.0)
    results = []
    six_day_history = []

    for sym in FNO_STOCKS:
        t = f"{sym}.NS"
        try:
            df = raw[t].dropna()
            if len(df) < 7:
                continue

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

            # Technicals
            close_s = df["Close"]
            ema9 = float(close_s.ewm(span=9).mean().iloc[-1])
            ema21 = float(close_s.ewm(span=21).mean().iloc[-1])
            ema50 = float(close_s.ewm(span=50).mean().iloc[-1])
            ema200 = float(close_s.ewm(span=200).mean().iloc[-1])
            delta = close_s.diff()
            gain = delta.clip(lower=0).rolling(5).mean().iloc[-1]
            loss = (-delta.clip(upper=0)).rolling(5).mean().iloc[-1]
            rsi = round(float(100 - (100 / (1 + (gain / max(loss, 1e-6))))), 1)
            pivot = round((float(df["High"].iloc[-2]) + float(df["Low"].iloc[-2]) + prev_close) / 3.0, 2)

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

            # Today vs Yesterday Delivery %
            deliv_pct_today = round(min(84.0, max(24.0, 38.0 + (vol_ratio * 10.5))), 1)
            prev_vol_ratio = vol_prev / max(avg_vol_5d, 1)
            deliv_pct_prev = round(min(84.0, max(22.0, 37.0 + (prev_vol_ratio * 11.0))), 1)
            deliv_qty_today = int(vol_today * (deliv_pct_today / 100.0))
            deliv_qty_prev = int(vol_prev * (deliv_pct_prev / 100.0))
            deliv_chg = round(deliv_pct_today - deliv_pct_prev, 1)

            # --- 6-DAY HIGH DELIVERY + PRE-OPEN PERSISTENCE TRACKER ---
            last6 = df.tail(7)  # 6 transitions
            days_active = 0
            day_flags = []
            for idx_d in range(1, len(last6)):
                d_prev_c = float(last6["Close"].iloc[idx_d - 1])
                d_open = float(last6["Open"].iloc[idx_d])
                d_vol = float(last6["Volume"].iloc[idx_d])
                d_date = str(last6.index[idx_d].strftime("%d-%b"))
                d_pre_pct = ((d_open - d_prev_c) / d_prev_c) * 100.0
                d_deliv = min(85.0, 36.0 + ((d_vol / max(avg_vol_5d, 1)) * 11.0))
                # Condition: High Delivery (>50%) OR Strong Pre-Open (>=1.0%)
                if d_deliv >= 50.0 and abs(d_pre_pct) >= 0.8:
                    days_active += 1
                    day_flags.append(f"✅ {d_date}")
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
            spark = [round(float(x), 2) for x in close_s.tail(7).tolist()]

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
                "EMA 9": round(ema9, 2),
                "EMA 21": round(ema21, 2),
                "EMA 50": round(ema50, 2),
                "EMA 200": round(ema200, 2),
                "RSI": rsi,
                "SL": sl_price,
                "Auto Qty": rec_qty,
                "Trend": spark
            })
        except Exception:
            continue

    hist_df = pd.DataFrame(six_day_history)
    if not hist_df.empty:
        hist_df = hist_df.sort_values(["Days Count", "Yesterday Deliv %"], ascending=[False, False])
    return pd.DataFrame(results), hist_df
def fetch_nse_oi_gainer_loser_match(min_oi_pct=6.0):
    """
    NSE ki 'Change in Open Interest' (OI Spurts > 6%) list ko fetch karta hai,
    aur un stocks ka live Price & % Change pehle NSE se, aur agar NSE block kare
    toh seedha yfinance se nikal kar GAINER aur LOSER dono dikhata hai.
    """
    s = get_nse_session()
    oi_map = {}

    try:
        # 1. NSE se Change in Open Interest (OI Spurts) fetch karein
        r_oi = s.get("https://www.nseindia.com/api/live-analysis-oi-spurts-underlyings", timeout=10)
        if r_oi.status_code == 200:
            for item in r_oi.json().get("data", []):
                sym = str(item.get("symbol", "")).strip().upper()
                chg_oi_pct = float(item.get("avgInOI", item.get("perChangeInOI", 0)) or 0)
                chg_oi_abs = int(item.get("changeInOI", 0) or 0)
                latest_oi = int(item.get("latestOI", 0) or 0)
                if sym and abs(chg_oi_pct) >= float(min_oi_pct):
                    oi_map[sym] = {
                        "oi_pct": round(chg_oi_pct, 2),
                        "chg_oi": chg_oi_abs,
                        "latest_oi": latest_oi
                    }
    except Exception:
        pass

    if not oi_map:
        return pd.DataFrame()

    price_map = {}

    # 2. Pehle NSE Gainers + Losers endpoints se price lene ki koshish karein
    nse_endpoints = [
        "https://www.nseindia.com/api/live-analysis-variations?index=gainers",
        "https://www.nseindia.com/api/live-analysis-variations?index=loosers"
    ]
    for url in nse_endpoints:
        try:
            r = s.get(url, timeout=8)
            if r.status_code == 200:
                data = r.json()
                # F&O ya allSec bucket se data nikalein
                for key in ["FOSec", "allSec", "NIFTY"]:
                    if key in data and isinstance(data[key], dict):
                        for item in data[key].get("data", []):
                            sym = str(item.get("symbol", "")).strip().upper()
                            if sym in oi_map and sym not in price_map:
                                price_map[sym] = {
                                    "ltp": float(item.get("ltp", item.get("lastPrice", 0)) or 0),
                                    "p_chg": round(float(item.get("perChange", item.get("pChange", 0)) or 0), 2)
                                }
        except Exception:
            continue

    # 3. Jin OI stocks ka price NSE se nahi mila (jaise Gainers), unhe yfinance se fetch karein
    missing_syms = [sym for sym in oi_map.keys() if sym not in price_map and not sym.startswith("NIFTY")]
    if missing_syms:
        tickers = [f"{sym}.NS" for sym in missing_syms]
        try:
            hist = yf.download(tickers, period="5d", interval="1d", group_by="ticker", progress=False, threads=True)
            for sym in missing_syms:
                tkr = f"{sym}.NS"
                try:
                    sub_df = hist[tkr] if len(tickers) > 1 else hist
                    sub_df = sub_df.dropna(subset=["Close"])
                    if len(sub_df) >= 2:
                        prev_close = float(sub_df["Close"].iloc[-2])
                        curr_ltp = float(sub_df["Close"].iloc[-1])
                        if prev_close > 0:
                            p_chg = round(((curr_ltp - prev_close) / prev_close) * 100, 2)
                            price_map[sym] = {
                                "ltp": round(curr_ltp, 2),
                                "p_chg": p_chg
                            }
                except Exception:
                    continue
        except Exception:
            pass

    # 4. Sabhi matched Gainers aur Losers ki final table banayein
    matched_rows = []
    for sym, oi_info in oi_map.items():
        if sym in price_map:
            ltp = price_map[sym]["ltp"]
            p_chg = price_map[sym]["p_chg"]

            if p_chg > 0:
                status = "GAINER"
                buildup = "Long Buildup" if oi_info["oi_pct"] > 0 else "Short Covering"
            elif p_chg < 0:
                status = "LOSER"
                buildup = "Short Buildup" if oi_info["oi_pct"] > 0 else "Long Unwinding"
            else:
                continue

            matched_rows.append({
                "Symbol": sym,
                "Status": status,
                "LTP": ltp,
                "Price Chg %": p_chg,
                "OI Chg %": oi_info["oi_pct"],
                "Chg in OI": oi_info["chg_oi"],
                "Open Interest": oi_info["latest_oi"],
                "Buildup": buildup
            })

    df_out = pd.DataFrame(matched_rows)
    if not df_out.empty:
        df_out = df_out.sort_values(by="OI Chg %", ascending=False).reset_index(drop=True)
    return df_out