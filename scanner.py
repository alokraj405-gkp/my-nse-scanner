import pandas as pd
import requests
import zipfile
import io
from NorenRestApiPy.NorenApi import NorenApi

class ShoonyaApiPy(NorenApi):
    def __init__(self):
        NorenApi.__init__(self, host='https://api.shoonya.com/NorenWClientTP/',
                          websocket='wss://api.shoonya.com/NorenWClientWSTP/')

def get_fno_symbols():
    """NSE और NFO मास्टर से सक्रिय F&O अंडरलाइंग स्टॉक्स की लिस्ट निकालता है"""
    url = "https://api.shoonya.com/NFO_symbols.txt.zip"
    r = requests.get(url)
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df_nfo = pd.read_csv(z.open('NFO_symbols.txt'))
    # केवल स्टॉक फ्यूचर्स (FUTSTK) के यूनिक सिंबल लें
    fno_stocks = df_nfo[df_nfo['Instrument'] == 'FUTSTK']['Symbol'].unique().tolist()
    return fno_stocks

def get_nse_equity_tokens(fno_stocks):
    """NSE इक्विटी टोकन और नाम मैप करता है"""
    url = "https://api.shoonya.com/NSE_symbols.txt.zip"
    r = requests.get(url)
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df_nse = pd.read_csv(z.open('NSE_symbols.txt'))
    df_eq = df_nse[(df_nse['Instrument'] == 'EQ') & (df_nse['Symbol'].isin(fno_stocks))]
    return df_eq[['Symbol', 'Token']].drop_duplicates()

def get_nfo_current_month_tokens(fno_stocks):
    """वर्तमान महीने के फ्यूचर्स कॉन्ट्रैक्ट के टोकन (Change in OI ट्रैक करने के लिए)"""
    url = "https://api.shoonya.com/NFO_symbols.txt.zip"
    r = requests.get(url)
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df_nfo = pd.read_csv(z.open('NFO_symbols.txt'))
    df_fut = df_nfo[(df_nfo['Instrument'] == 'FUTSTK') & (df_nfo['Symbol'].isin(fno_stocks))].copy()
    df_fut['Expiry'] = pd.to_datetime(df_fut['Expiry'])
    nearest_expiry = df_fut['Expiry'].min()
    df_curr = df_fut[df_fut['Expiry'] == nearest_expiry]
    return df_curr[['Symbol', 'Token']].drop_duplicates()

def fetch_piyush_trading_data(api):
    """आपके 5 मुख्य फ़िल्टर के लिए लाइव डेटा प्रोसेस करता है"""
    fno_stocks = get_fno_symbols()
    eq_df = get_nse_equity_tokens(fno_stocks)
    fut_df = get_nfo_current_month_tokens(fno_stocks)
    fut_map = dict(zip(fut_df['Symbol'], fut_df['Token']))

    records = []
    for _, row in eq_df.iterrows():
        sym = row['Symbol']
        eq_tok = str(row['Token'])
        
        q_eq = api.get_quotes(exchange='NSE', token=eq_tok)
        if not q_eq or q_eq.get('stat') != 'Ok':
            continue

        ltp = float(q_eq.get('lp', 0))
        prev_close = float(q_eq.get('c', 0))
        open_price = float(q_eq.get('o', 0))

        if prev_close == 0:
            continue

        pct_change = round(((ltp - prev_close) / prev_close) * 100, 2)
        pre_open_pct = round(((open_price - prev_close) / prev_close) * 100, 2) if open_price > 0 else pct_change

        # Futures OI डेटा (Change in OI % के लिए)
        oi_change_pct = 0.0
        fut_tok = str(fut_map.get(sym, ''))
        if fut_tok:
            q_fut = api.get_quotes(exchange='NFO', token=fut_tok)
            if q_fut and q_fut.get('stat') == 'Ok':
                curr_oi = float(q_fut.get('oi', 0))
                prev_oi = float(q_fut.get('poi', 0))
                if prev_oi > 0:
                    oi_change_pct = round(((curr_oi - prev_oi) / prev_oi) * 100, 2)

        records.append({
            'Symbol': sym,
            'Prev Close': prev_close,
            'Open (Pre-Open)': open_price,
            'LTP': ltp,
            'Pre-Open %': pre_open_pct,
            'Change %': pct_change,
            'OI Change %': oi_change_pct
        })

    df = pd.DataFrame(records)
    if df.empty:
        return {}

    # 1. Pre-Open Market Breadth (F&O Securities)
    advances = int((df['Pre-Open %'] > 0).sum())
    declines = int((df['Pre-Open %'] < 0).sum())
    unchanged = int((df['Pre-Open %'] == 0).sum())

    # 2. Top 20 Gainers / Losers (F&O Securities)
    top_20_gainers = df[df['Change %'] > 0].sort_values(by='Change %', ascending=False).head(20)
    top_20_losers = df[df['Change %'] < 0].sort_values(by='Change %', ascending=True).head(20)

    # 3. Pre-Open Order Collection Closed (>= +1.5% या <= -1.5%)
    pre_open_movers = df[(df['Pre-Open %'] >= 1.5) | (df['Pre-Open %'] <= -1.5)].sort_values(
        by='Pre-Open %', ascending=False
    )

    # 4. Derivatives Market Change in OI (> 7% से ऊपर)
    high_oi_df = df[df['OI Change %'] > 7.0].sort_values(by='OI Change %', ascending=False)

    # 5. Overlap: Top 20 Gainers/Losers में हो AND OI Change > 7% हो
    overlap_gainers = top_20_gainers[top_20_gainers['OI Change %'] > 7.0]
    overlap_losers = top_20_losers[top_20_losers['OI Change %'] > 7.0]

    return {
        'breadth': {'Advances': advances, 'Declines': declines, 'Unchanged': unchanged},
        'top_20_gainers': top_20_gainers,
        'top_20_losers': top_20_losers,
        'pre_open_movers': pre_open_movers,
        'high_oi': high_oi_df,
        'overlap_gainers': overlap_gainers,
        'overlap_losers': overlap_losers
    }
