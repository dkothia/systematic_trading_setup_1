"""
Detailed diagnostic: Which exact conditions are met/failed?
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

import yfinance as yf
import pandas as pd
from data.fetcher import DataFetcher

# Download 2020-2021 data
print("Analyzing which conditions are met in 2020-2021 bull market...")
ndx_df = yf.download("^NDX", start="2019-01-01", end="2022-01-01", auto_adjust=True, progress=False)
vix_df = yf.download("^VIX", start="2019-01-01", end="2022-01-01", auto_adjust=True, progress=False)
if isinstance(vix_df.columns, pd.MultiIndex):
    vix_df.columns = vix_df.columns.get_level_values(0)
vix_df = vix_df[["Close"]].rename(columns={"Close": "vix"})

fetcher = DataFetcher()

# Track which conditions are met
condition_stats = {
    'c1_ma250': 0,
    'c2_ma20': 0,
    'c3_bb': 0,
    'c4_bb_days': 0,
    'c5_roc5': 0,
    'c6_roc20': 0,
}

dates_2020_2021 = [d for d in ndx_df.index if '2020' <= str(d) <= '2021']
total_days = 0

print("\nSampling 10 random days to see actual values:\n")
sample_dates = dates_2020_2021[250::50][:10]

for date in sample_dates:
    signals = fetcher.get_signals_data_for_date(ndx_df, date, vix_df)
    
    c1 = signals['ndx_vs_ma250_pct'] > 0.0
    c2 = 0.0 <= signals['ndx_vs_ma20_pct'] <= 10.0
    c3 = -2.0 <= signals['bb_vs_upper_pct'] <= 4.0
    c4 = signals['bb_days_above_upper'] >= 1
    c5 = signals['roc_5d'] > 0.0
    c6 = signals['roc_20d'] > 0.0
    
    print(f"{str(date.date())}")
    print(f"  MA250: {signals['ndx_vs_ma250_pct']:+6.2f}% {'✓' if c1 else '✗'}  (need > 0%)")
    print(f"  MA20:  {signals['ndx_vs_ma20_pct']:+6.2f}% {'✓' if c2 else '✗'}  (need 0-10%)")
    print(f"  BB:    {signals['bb_vs_upper_pct']:+6.2f}% {'✓' if c3 else '✗'}  (need -2% to +4%)")
    print(f"  BBday: {signals['bb_days_above_upper']:6d}  {'✓' if c4 else '✗'}  (need >= 1)")
    print(f"  ROC5:  {signals['roc_5d']:+6.2f}% {'✓' if c5 else '✗'}  (need > 0%)")
    print(f"  ROC20: {signals['roc_20d']:+6.2f}% {'✓' if c6 else '✗'}  (need > 0%)")
    print()

# Now count across all days
print("="*60)
print("Counting across ALL 2020-2021 days:\n")

for date in dates_2020_2021[250:]:
    try:
        signals = fetcher.get_signals_data_for_date(ndx_df, date, vix_df)
        
        if signals['ndx_vs_ma250_pct'] > 0.0:
            condition_stats['c1_ma250'] += 1
        if 0.0 <= signals['ndx_vs_ma20_pct'] <= 10.0:
            condition_stats['c2_ma20'] += 1
        if -2.0 <= signals['bb_vs_upper_pct'] <= 4.0:
            condition_stats['c3_bb'] += 1
        if signals['bb_days_above_upper'] >= 1:
            condition_stats['c4_bb_days'] += 1
        if signals['roc_5d'] > 0.0:
            condition_stats['c5_roc5'] += 1
        if signals['roc_20d'] > 0.0:
            condition_stats['c6_roc20'] += 1
        
        total_days += 1
    except:
        pass

print(f"Out of {total_days} trading days in 2020-2021:\n")
for key, count in condition_stats.items():
    pct = (count / total_days) * 100
    name = {
        'c1_ma250': 'C1: NDX > 0% above MA250',
        'c2_ma20': 'C2: NDX 0-10% above MA20',
        'c3_bb': 'C3: BB -2% to +4% of upper',
        'c4_bb_days': 'C4: BB days >= 1',
        'c5_roc5': 'C5: ROC 5d > 0%',
        'c6_roc20': 'C6: ROC 20d > 0%',
    }[key]
    bar = "█" * int(pct / 2)
    print(f"  {name}: {count:3d} days ({pct:5.1f}%) {bar}")

print("\n" + "="*60)
print("CONCLUSION:")
print("Conditions that fail most often are the biggest blockers.")
print("="*60)
