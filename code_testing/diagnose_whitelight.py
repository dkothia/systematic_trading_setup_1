"""
Diagnostic script to understand why Whitelight systems aren't firing
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

import yfinance as yf
import pandas as pd
from data.fetcher import DataFetcher

# Download NDX and VIX for 2015-2024
print("Downloading historical data...")
ndx_df = yf.download("^NDX", start="2015-01-01", end="2024-01-01", auto_adjust=True, progress=False)
vix_df = yf.download("^VIX", start="2015-01-01", end="2024-01-01", auto_adjust=True, progress=False)
vix_df = vix_df[["Close"]].rename(columns={"Close": "vix"})

fetcher = DataFetcher()

# Sample 10 random dates and check conditions
print("\nSampling 10 dates to check market conditions:\n")
sample_dates = ndx_df.index[250::200][:10]  # Skip first 250 for MA250, then every 200 days

for date in sample_dates:
    signals = fetcher.get_signals_data_for_date(ndx_df, date, vix_df)
    print(f"\n{'='*60}")
    print(f"Date: {date.date()}")
    print(f"  NDX vs MA20:  {signals['ndx_vs_ma20_pct']:+7.2f}%")
    print(f"  NDX vs MA250: {signals['ndx_vs_ma250_pct']:+7.2f}%")
    print(f"  BB vs upper:  {signals['bb_vs_upper_pct']:+7.2f}%")
    print(f"  BB days above: {signals['bb_days_above_upper']}")
    print(f"  ROC 5d:       {signals['roc_5d']:+7.2f}%")
    print(f"  ROC 20d:      {signals['roc_20d']:+7.2f}%")
    print(f"  VIX:          {signals['vix']:7.2f}")
    
    # Check if any system would fire
    # System 1: Momentum Long
    sys1_conditions = [
        signals['ndx_vs_ma250_pct'] > 1.0,
        1.0 < signals['ndx_vs_ma20_pct'] < 8.0,
        0.0 <= signals['bb_vs_upper_pct'] <= 2.0,
        signals['bb_days_above_upper'] >= 3,
        signals['roc_5d'] > 1.0,
        signals['roc_20d'] > 3.0
    ]
    if all(sys1_conditions):
        print("  ✅ System 1 would FIRE!")
    
    # System 7: Mean Rev Short
    sys7_conditions = [
        signals['ndx_vs_ma250_pct'] > 15.0,
        signals['ndx_vs_ma20_pct'] > 8.0,
        signals['bb_vs_upper_pct'] > 4.0,
        signals['roc_5d'] > 5.0,
        signals['roc_20d'] > 10.0
    ]
    if all(sys7_conditions):
        print("  ✅ System 7 would FIRE!")

print("\n\nStatistics over entire period:")
all_signals = []
for date in ndx_df.index[250:]:
    try:
        signals = fetcher.get_signals_data_for_date(ndx_df, date, vix_df)
        all_signals.append(signals)
    except:
        pass

df = pd.DataFrame(all_signals)
print(f"\nNDX vs MA20:")
print(f"  Min:  {df['ndx_vs_ma20_pct'].min():+7.2f}%")
print(f"  Max:  {df['ndx_vs_ma20_pct'].max():+7.2f}%")
print(f"  Mean: {df['ndx_vs_ma20_pct'].mean():+7.2f}%")

print(f"\nNDX vs MA250:")
print(f"  Min:  {df['ndx_vs_ma250_pct'].min():+7.2f}%")
print(f"  Max:  {df['ndx_vs_ma250_pct'].max():+7.2f}%")
print(f"  Mean: {df['ndx_vs_ma250_pct'].mean():+7.2f}%")

print(f"\nBB vs upper:")
print(f"  Min:  {df['bb_vs_upper_pct'].min():+7.2f}%")
print(f"  Max:  {df['bb_vs_upper_pct'].max():+7.2f}%")
print(f"  Mean: {df['bb_vs_upper_pct'].mean():+7.2f}%")

print(f"\nBB days above upper:")
print(f"  Max:  {df['bb_days_above_upper'].max()}")

print(f"\nROC 5d:")
print(f"  Min:  {df['roc_5d'].min():+7.2f}%")
print(f"  Max:  {df['roc_5d'].max():+7.2f}%")

print(f"\nROC 20d:")
print(f"  Min:  {df['roc_20d'].min():+7.2f}%")
print(f"  Max:  {df['roc_20d'].max():+7.2f}%")
