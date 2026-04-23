"""
Diagnostic: Check how close systems get to firing
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

import yfinance as yf
import pandas as pd
from data.fetcher import DataFetcher
from strategies.systems.system1_momentum_long import System1MomentumLong

# Download data for 2023-2024
print("Downloading NDX and VIX for 2023-2024...")
ndx_df = yf.download("^NDX", start="2023-01-01", end="2024-12-31", auto_adjust=True, progress=False)
vix_df = yf.download("^VIX", start="2023-01-01", end="2024-12-31", auto_adjust=True, progress=False)
if isinstance(vix_df.columns, pd.MultiIndex):
    vix_df.columns = vix_df.columns.get_level_values(0)
vix_df = vix_df[["Close"]].rename(columns={"Close": "vix"})

fetcher = DataFetcher()
system1 = System1MomentumLong()

print("\nChecking System 1 (Momentum Long) conditions across 2023-2024...\n")

closest_dates = []

for i, date in enumerate(ndx_df.index[250:]):  # Skip first 250 for MA250
    try:
        signals = fetcher.get_signals_data_for_date(ndx_df, date, vix_df)
        
        # Check System 1 conditions
        c1 = signals['ndx_vs_ma250_pct'] > 1.0
        c2 = 1.0 <= signals['ndx_vs_ma20_pct'] <= 8.0
        c3 = 0.0 <= signals['bb_vs_upper_pct'] <= 2.0
        c4 = signals['bb_days_above_upper'] >= 3
        c5 = signals['roc_5d'] > 1.0
        c6 = signals['roc_20d'] > 3.0
        
        conditions_met = sum([c1, c2, c3, c4, c5, c6])
        
        if conditions_met >= 4:  # 4 or more conditions met
            closest_dates.append({
                'date': date,
                'conditions_met': conditions_met,
                'ndx_vs_ma250': signals['ndx_vs_ma250_pct'],
                'ndx_vs_ma20': signals['ndx_vs_ma20_pct'],
                'bb_vs_upper': signals['bb_vs_upper_pct'],
                'bb_days': signals['bb_days_above_upper'],
                'roc_5d': signals['roc_5d'],
                'roc_20d': signals['roc_20d'],
                'c1': c1, 'c2': c2, 'c3': c3, 'c4': c4, 'c5': c5, 'c6': c6
            })
    except Exception as e:
        pass

# Sort by conditions_met
closest_dates.sort(key=lambda x: x['conditions_met'], reverse=True)

print("Top 10 dates closest to firing System 1:\n")
print(f"{'Date':<12} {'Met':>3}/6  {'MA250':>7}  {'MA20':>7}  {'BB':>7}  {'BBdays':>7}  {'ROC5d':>7}  {'ROC20d':>7}  Failed")
print("="*100)

for d in closest_dates[:10]:
    failed = []
    if not d['c1']: failed.append('MA250')
    if not d['c2']: failed.append('MA20')
    if not d['c3']: failed.append('BB')
    if not d['c4']: failed.append('BBdays')
    if not d['c5']: failed.append('ROC5d')
    if not d['c6']: failed.append('ROC20d')
    
    print(f"{str(d['date'].date()):<12} {d['conditions_met']:>3}/6  "
          f"{d['ndx_vs_ma250']:>+6.1f}%  {d['ndx_vs_ma20']:>+6.1f}%  "
          f"{d['bb_vs_upper']:>+6.1f}%  {d['bb_days']:>7}  "
          f"{d['roc_5d']:>+6.1f}%  {d['roc_20d']:>+6.1f}%  {', '.join(failed)}")

print(f"\n\nMax conditions met at once: {closest_dates[0]['conditions_met']}/6")
print("\nThis shows which conditions are preventing trades.")
