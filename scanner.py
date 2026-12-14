import time
from datetime import datetime
import pandas as pd
import requests
import pyotp
import yfinance as yf
from NorenRestApiPy.NorenApi import NorenApi
try:
    import config
except ImportError:
    config = None

# Top Liquid NSE F&O Stocks
FNO_STOCKS = [
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "SBIN", "ITC", "LT",
    "AXISBANK", "TATAMOTORS", "LUPIN", "COFORGE", "TATAELXSI", "HINDALCO",
    "TITAN", "ONGC", "MARUTI", "BAJFINANCE", "KOTAKBANK", "BHARTIARTL",
    "SUNPHARMA", "ADANIENT", "ADANIPORTS", "M&M", "NTPC", "POWERGRID",
    "TATASTEEL", "JSWSTEEL", "TECHM", "WIPRO"
]

def get_api():
    if config is None:
        return None
    try:
        api = NorenApi(
            host='https://api.shoonya.com/NorenWClientTP/',
            websocket='wss://api.shoonya.com/NorenWClientWSTP/'
        )
        totp = pyotp.TOTP(config.TOTP_SECRET).now()
        res = api.login(
            userid=config.USER_ID,
            password=config.PASSWORD,
            twoFA=totp,
            vendor_code=config.VENDOR_CODE,
            api_secret=config.API_SECRET,
            imei=config.IMEI
        )
        if res and res.get('stat') == 'Ok':
            return api
    except Exception:
        return None
    return None

def calculate_pivots(high, low, close):
    p = (high + low + close) / 3.0
    return {
        'P': p,
        'R1': (2 * p) - low,
        'S1': (2 * p) - high,
        'R2': p + (high - low),
        'S2': p - (high - low)
    }

def calculate_position(entry, sl, side, capital, risk_pct, leverage=5.0):
    risk_amount = capital * (risk_pct / 100.0)
    per_share_risk = abs(entry - sl)
    if per_share_risk <= 0.05:
        per_share_risk = round(entry * 0.005, 2)
        sl = round(entry - per_share_risk, 2) if side == "B" else round(entry + per_share_risk, 2)

    qty_by_risk = int(risk_amount // per_share_risk)
    max_affordable_qty = int((capital * leverage) // entry)
    final_qty = max(1, min(qty_by_risk, max_affordable_qty))
    margin_used = round((final_qty * entry) / leverage, 2)

    return {
        "Entry": round(entry, 2),
        "SL": round(sl, 2),
        "Risk_Per_Share": round(per_share_risk, 2),
        "Qty": final_qty,
        "Max_Loss": round(final_qty * per_share_risk, 2),
        "Capital_Needed": margin_used
    }

def fetch_nse_oi_and_preopen(capital=50000, risk_pct=1.0, leverage=5.0, min_oi_chg=5.0, min_price_chg=2.0):
    """NSE India ki official live API se Pre-Open/F&O Movers + OI Spurts ka common data nikalta hai"""
    common_gainers = []
    common_losers = []
    oi_only_list = []
    preopen_only_list = []

    session = requests.Session()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, /",
        "Referer": "https://www.nseindia.com/market-data/oi-spurts"
    }

    try:
        # NSE Cookie initialize karna
        session.get("https://www.nseindia.com", headers=headers, timeout=8)
        time.sleep(0.5)

        # 1. OI Spurts Fetch
        oi_resp = session.get("https://www.nseindia.com/api/live-analysis-oi-spurts-underlyings", headers=headers, timeout=10)
        oi_map = {}
        if oi_resp.status_code == 200:
            oi_data = oi_resp.json().get("data", [])
            for row in oi_data:
                sym = row.get("symbol", "").strip()
                chg_oi_pct = float(row.get("avgInOI", 0) or row.get("changeInOpenInterest", 0) or 0)
                ltp = float(row.get("underlyingValue", 0) or 0)
                if sym and abs(chg_oi_pct) >= min_oi_chg:
                    oi_map[sym] = {"oi_pct": round(chg_oi_pct, 2), "ltp": ltp}
                    if ltp > 0:
                        pos = calculate_position(ltp, ltp * 0.99, "B", capital, risk_pct, leverage)
                        oi_only_list.append({
                            "Symbol": f"{sym}-EQ",
                            "Side": "B",
                            "Setup": f"OI Change: +{round(chg_oi_pct, 2)}%",
                            **pos
                        })

        # 2. Pre-Open / F&O Movers Fetch
        pre_resp = session.get("https://www.nseindia.com/api/market-data-pre-open?key=FO", headers=headers, timeout=10)
        if pre_resp.status_code == 200:
            pre_data = pre_resp.json().get("data", [])
            for item in pre_data:
                meta = item.get("metadata", {})
                sym = meta.get("symbol", "").strip()
                p_chg = float(meta.get("pChange", 0) or 0)
                iep = float(meta.get("iep", 0) or meta.get("lastPrice", 0) or 0)

                if sym and abs(p_chg) >= min_price_chg and iep > 0:
                    side = "B" if p_chg > 0 else "S"
                    sl = iep * 0.99 if side == "B" else iep * 1.01
                    pos = calculate_position(iep, sl, side, capital, risk_pct, leverage)

                    preopen_only_list.append({
                        "Symbol": f"{sym}-EQ",
                        "Side": side,
                        "Setup": f"Pre-Open Move: {round(p_chg, 2)}%",
                        **pos
                    })

                    # Check Common (Pre-Open > 2% AND OI Spurt > 5%)
                    if sym in oi_map:
                        oi_val = oi_map[sym]["oi_pct"]
                        record = {
                            "Symbol": f"{sym}-EQ",
                            "Side": side,
                            "Setup": f"Price: {round(p_chg, 2)}% | OI Spurt: +{oi_val}%",
                            **pos
                        }
                        if p_chg > 0:
                            common_gainers.append(record)
                        else:
                            common_losers.append(record)

    except Exception:
        pass

    return common_gainers, common_losers, oi_only_list, preopen_only_list

def run_all_12_scanners(interval="5m", capital=50000, risk_pct=1.0, leverage=5.0, custom_rules=None):
    """12 alag-alag strategy lists + user ki custom lists ek saath scan karta hai"""
    lists = {
        "01. Pre-Open + OI Common Gainers (09:08–09:45)": [],
        "02. Pre-Open + OI Common Losers (09:08–09:45)": [],
        "03. Pre-Open >2% Movers Only (09:08–09:15)": [],
        "04. High OI Spurt >5% F&O (09:15–15:15)": [],
        "05. Pivot Breakout Buy + 2-Candle (09:15–10:30)": [],
        "06. Pivot Breakdown Sell + 2-Candle (09:15–10:30)": [],
        "07. Bullish Trend: Price > VWAP & 5>9>13 EMA (09:30–14:45)": [],
        "08. Bearish Trend: Price < VWAP & 5<9<13 EMA (09:30–14:45)": [],
        "09. Golden Momentum: Above 200 EMA + VWAP (10:00–15:00)": [],
        "10. Lowest Volume Pullback Buy (10:15–14:30)": [],
        "11. Gap-Up >1.5% Sustaining Above Open (09:20–11:00)": [],
        "12. Gap-Down >1.5% Sustaining Below Open (09:20–11:00)": []
    }

    # NSE Pre-Open & OI Common Gainers/Losers fetch karna
    c_gain, c_loss, oi_list, pre_list = fetch_nse_oi_and_preopen(capital, risk_pct, leverage)
    lists["01. Pre-Open + OI Common Gainers (09:08–09:45)"] = c_gain
    lists["02. Pre-Open + OI Common Losers (09:08–09:45)"] = c_loss
    lists["03. Pre-Open >2% Movers Only (09:08–09:15)"] = pre_list
    lists["04. High OI Spurt >5% F&O (09:15–15:15)"] = oi_list

    # Custom user-created lists ke liye khali slots
    if custom_rules:
        for rule in custom_rules:
            lists[f"★ {rule['name']} ({rule['time_window']})"] = []

    # Technical & Price-Action Scan (yfinance live NSE feed)
    for sym in FNO_STOCKS:
        try:
            df = yf.download(f"{sym}.NS", period="10d", interval=interval, progress=False)
            if df.empty or len(df) < 30:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            df['EMA_5'] = df['Close'].ewm(span=5, adjust=False).mean()
            df['EMA_9'] = df['Close'].ewm(span=9, adjust=False).mean()
            df['EMA_13'] = df['Close'].ewm(span=13, adjust=False).mean()
            df['EMA_200'] = df['Close'].ewm(span=200, adjust=False).mean()

            df.index = df.index.tz_convert('Asia/Kolkata')
            today_date = df.index[-1].date()
            today_df = df[df.index.date == today_date].copy()
            prev_df = df[df.index.date < today_date]

            if today_df.empty or prev_df.empty:
                continue

            tp = (today_df['High'] + today_df['Low'] + today_df['Close']) / 3
            today_df['VWAP'] = (tp * today_df['Volume']).cumsum() / today_df['Volume'].cumsum()

            latest = today_df.iloc[-1]
            prev_c = today_df.iloc[-2] if len(today_df) >= 2 else latest
            entry = float(latest['Close'])

            last_day_df = prev_df[prev_df.index.date == prev_df.index[-1].date()]
            prev_close = float(last_day_df['Close'].iloc[-1])
            open_price = float(today_df['Open'].iloc[0])
            gap_pct = ((open_price - prev_close) / prev_close) * 100

            # 05 & 06: Pivot Breakout / Breakdown
            pivots = calculate_pivots(float(last_day_df['High'].max()), float(last_day_df['Low'].min()), prev_close)
            if abs(gap_pct) >= 1.5 and len(today_df) >= 3:
                if any(abs((open_price - v) / v) * 100 <= 0.45 for v in pivots.values()):
                    c1, c2 = today_df.iloc[-3], today_df.iloc[-2]
                    for lvl, p_val in pivots.items():
                        if c1['Open'] < p_val and c1['Close'] > p_val and c2['Close'] > c1['High']:
                            pos = calculate_position(float(c2['Close']), min(float(c1['Low']), p_val), "B", capital, risk_pct, leverage)
                            lists["05. Pivot Breakout Buy + 2-Candle (09:15–10:30)"].append({
                                "Symbol": f"{sym}-EQ", "Side": "B", "Setup": f"Gap: {round(gap_pct, 2)}% | Crossed {lvl}", **pos
                            })
                            break
                        if c1['Open'] > p_val and c1['Close'] < p_val and c2['Close'] < c1['Low']:
                            pos = calculate_position(float(c2['Close']), max(float(c1['High']), p_val), "S", capital, risk_pct, leverage)
                            lists["06. Pivot Breakdown Sell + 2-Candle (09:15–10:30)"].append({
                                "Symbol": f"{sym}-EQ", "Side": "S", "Setup": f"Gap: {round(gap_pct, 2)}% | Crossed {lvl}", **pos
                            })
                            break

            # 07: Bullish VWAP + EMA
            if latest['Close'] > latest['VWAP'] and latest['EMA_5'] > latest['EMA_9'] > latest['EMA_13']:
                pos = calculate_position(entry, min(float(prev_c['Low']), float(latest['EMA_13'])), "B", capital, risk_pct, leverage)
                lists["07. Bullish Trend: Price > VWAP & 5>9>13 EMA (09:30–14:45)"].append({
                    "Symbol": f"{sym}-EQ", "Side": "B", "Setup": f"VWAP: ₹{round(latest['VWAP'], 2)} | 9EMA: ₹{round(latest['EMA_9'], 2)}", **pos
                })

            # 08: Bearish VWAP + EMA
            if latest['Close'] < latest['VWAP'] and latest['EMA_5'] < latest['EMA_9'] < latest['EMA_13']:
                pos = calculate_position(entry, max(float(prev_c['High']), float(latest['EMA_13'])), "S", capital, risk_pct, leverage)
                lists["08. Bearish Trend: Price < VWAP & 5<9<13 EMA (09:30–14:45)"].append({
                    "Symbol": f"{sym}-EQ", "Side": "S", "Setup": f"VWAP: ₹{round(latest['VWAP'], 2)} | 9EMA: ₹{round(latest['EMA_9'], 2)}", **pos
                })

            # 09: Above 200 EMA + VWAP
            if latest['Close'] > latest['EMA_200'] and latest['Close'] > latest['VWAP'] and latest['EMA_9'] > latest['EMA_13']:
                pos = calculate_position(entry, float(latest['VWAP']), "B", capital, risk_pct, leverage)
                lists["09. Golden Momentum: Above 200 EMA + VWAP (10:00–15:00)"].append({
                    "Symbol": f"{sym}-EQ", "Side": "B", "Setup": f"200EMA: ₹{round(latest['EMA_200'], 2)} | VWAP: ₹{round(latest['VWAP'], 2)}", **pos
                })

            # 10: Lowest Volume Pullback
            if len(today_df) >= 10 and latest['Close'] > latest['VWAP']:
                recent_vols = today_df['Volume'].iloc[-10:]
                if latest['Volume'] == recent_vols.min():
                    pos = calculate_position(entry, float(latest['Low']), "B", capital, risk_pct, leverage)
                    lists["10. Lowest Volume Pullback Buy (10:15–14:30)"].append({
                        "Symbol": f"{sym}-EQ", "Side": "B", "Setup": f"10-Candle Lowest Vol | VWAP: ₹{round(latest['VWAP'], 2)}", **pos
                    })

            # 11 & 12: Gap-Up / Gap-Down Sustaining
            if gap_pct >= 1.5 and latest['Close'] > open_price:
                pos = calculate_position(entry, open_price, "B", capital, risk_pct, leverage)
                lists["11. Gap-Up >1.5% Sustaining Above Open (09:20–11:00)"].append({
                    "Symbol": f"{sym}-EQ", "Side": "B", "Setup": f"Gap: +{round(gap_pct, 2)}% | Open: ₹{round(open_price, 2)}", **pos
                })
            elif gap_pct <= -1.5 and latest['Close'] < open_price:
                pos = calculate_position(entry, open_price, "S", capital, risk_pct, leverage)
                lists["12. Gap-Down >1.5% Sustaining Below Open (09:20–11:00)"].append({
                    "Symbol": f"{sym}-EQ", "Side": "S", "Setup": f"Gap: {round(gap_pct, 2)}% | Open: ₹{round(open_price, 2)}", **pos
                })

            # Custom User Lists Evaluation
            if custom_rules:
                for rule in custom_rules:
                    key = f"★ {rule['name']} ({rule['time_window']})"
                    if abs(gap_pct) >= rule['min_move_pct']:
                        if (rule['vwap_cond'] == "Above VWAP" and latest['Close'] > latest['VWAP']) or \
                           (rule['vwap_cond'] == "Below VWAP" and latest['Close'] < latest['VWAP']) or \
                           (rule['vwap_cond'] == "Any"):
                            side = "B" if rule['side'] == "Buy" else "S"
                            sl = float(prev_c['Low']) if side == "B" else float(prev_c['High'])
                            pos = calculate_position(entry, sl, side, capital, risk_pct, leverage)
                            lists[key].append({
                                "Symbol": f"{sym}-EQ", "Side": side,
                                "Setup": f"Move: {round(gap_pct, 2)}% | {rule['vwap_cond']}", **pos
                            })

        except Exception:
            continue

    return lists

def place_auto_order(api, symbol, side="B", qty=1):
    return api.place_order(
        buy_or_sell=side, product_type='I', exchange='NSE',
        tradingsymbol=symbol, quantity=qty, discloseqty=0,
        price_type='MKT', price=0, trigger_price=None,
        retention='DAY', remarks='MyAutoScanner'
    )
