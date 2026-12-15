def fetch_nse_oi_gainer_loser_match(min_oi_pct=6.0):
    """
    NSE ki Derivatives 'Change in Open Interest' (OI Spurts > 6%) list ko
    Capital Market 'F&O Securities Top Gainers & Losers' list se match karke
    batata hai ki stock GAINER hai ya LOSER.
    """
    s = get_nse_session()
    oi_map = {}
    gainers_map = {}
    losers_map = {}

    try:
        r_oi = s.get("https://www.nseindia.com/api/live-analysis-oi-spurts-underlyings", timeout=8)
        if r_oi.status_code == 200:
            for item in r_oi.json().get("data", []):
                sym = str(item.get("symbol", "")).strip().upper()
                chg_oi_pct = float(item.get("avgInOI", item.get("perChangeInOI", item.get("pChange", 0))) or 0)
                chg_oi_abs = int(item.get("changeInOI", 0) or 0)
                latest_oi = int(item.get("latestOI", 0) or 0)
                if sym and abs(chg_oi_pct) > float(min_oi_pct):
                    oi_map[sym] = {
                        "OI Chg %": round(chg_oi_pct, 2),
                        "Chg in OI": chg_oi_abs,
                        "Open Interest": latest_oi,
                    }
    except Exception:
        pass

    try:
        r_gl = s.get("https://www.nseindia.com/api/live-analysis-variations?index=fno", timeout=8)
        if r_gl.status_code == 200:
            gl_data = r_gl.json()
            for g in gl_data.get("FOSec", {}).get("data", []) or gl_data.get("gainers", {}).get("data", []):
                sym = str(g.get("symbol", "")).strip().upper()
                pchg = float(g.get("perChange", g.get("pChange", 0)) or 0)
                ltp = float(g.get("ltp", g.get("lastPrice", 0)) or 0)
                if sym and pchg > 0:
                    gainers_map[sym] = {"LTP": ltp, "Price Chg %": round(pchg, 2)}

            for l in gl_data.get("losers", {}).get("data", []):
                sym = str(l.get("symbol", "")).strip().upper()
                pchg = float(l.get("perChange", l.get("pChange", 0)) or 0)
                ltp = float(l.get("ltp", l.get("lastPrice", 0)) or 0)
                if sym:
                    losers_map[sym] = {"LTP": ltp, "Price Chg %": round(pchg, 2)}
    except Exception:
        pass

    if not losers_map:
        try:
            r_los = s.get("https://www.nseindia.com/api/live-analysis-variations?index=loosers", timeout=8)
            if r_los.status_code == 200:
                for l in r_los.json().get("FOSec", {}).get("data", []):
                    sym = str(l.get("symbol", "")).strip().upper()
                    pchg = float(l.get("perChange", l.get("pChange", 0)) or 0)
                    ltp = float(l.get("ltp", l.get("lastPrice", 0)) or 0)
                    if sym:
                        losers_map[sym] = {"LTP": ltp, "Price Chg %": round(pchg, 2)}
        except Exception:
            pass

    matched_rows = []
    for sym, oi_info in oi_map.items():
        if sym in gainers_map:
            matched_rows.append({
                "Symbol": sym,
                "Status": "GAINER",
                "LTP": gainers_map[sym]["LTP"],
                "Price Chg %": gainers_map[sym]["Price Chg %"],
                "OI Chg %": oi_info["OI Chg %"],
                "Chg in OI": oi_info["Chg in OI"],
                "Open Interest": oi_info["Open Interest"],
                "Buildup": "Long Buildup",
            })
        elif sym in losers_map:
            matched_rows.append({
                "Symbol": sym,
                "Status": "LOSER",
                "LTP": losers_map[sym]["LTP"],
                "Price Chg %": losers_map[sym]["Price Chg %"],
                "OI Chg %": oi_info["OI Chg %"],
                "Chg in OI": oi_info["Chg in OI"],
                "Open Interest": oi_info["Open Interest"],
                "Buildup": "Short Buildup",
            })

    res_df = pd.DataFrame(matched_rows)
    if not res_df.empty:
        res_df = res_df.sort_values(by="OI Chg %", ascending=False).reset_index(drop=True)
    return res_df
    def fetch_indices():
    s = get_nse_session()
    indices_data = {}
    try:
        r = s.get("https://www.nseindia.com/api/allIndices", timeout=8)
        if r.status_code == 200:
            for item in r.json().get("data", []):
                name = str(item.get("index", "")).strip()
                if name in ["NIFTY 50", "NIFTY BANK", "NIFTY FIN SERVICE", "INDIA VIX"]:
                    indices_data[name] = {
                        "last": float(item.get("last", 0) or 0),
                        "percentChange": float(item.get("percentChange", 0) or 0),
                    }
    except Exception:
        pass
    return indices_data