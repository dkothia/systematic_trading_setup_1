#!/usr/bin/env python3
"""
Simplified script to check signals for 2021-07-15
No dependencies on the trading bot codebase
"""
import pandas as pd
import yfinance as yf

print("Downloading NDX data...")
ndx = yf.download("^NDX", start="2020-01-01", end="2022-01-01", progress=False)

if ndx.empty:
    print("ERROR: Failed to download data")
    exit(1)

# Flatten column MultiIndex if present
if isinstance(ndx.columns, pd.MultiIndex):
    ndx.columns = ndx.columns.droplevel(1)

print(f"Downloaded {len(ndx)} days\n")

# Calculate indicators
ndx['ma20'] = ndx['Close'].rolling(20).mean()
ndx['ma250'] = ndx['Close'].rolling(250).mean()

# Bollinger Bands
ndx['bb_mid'] = ndx['Close'].rolling(20).mean()
ndx['bb_std'] = ndx['Close'].rolling(20).std()
ndx['bb_upper'] = ndx['bb_mid'] + (2 * ndx['bb_std'])
ndx['bb_lower'] = ndx['bb_mid'] - (2 * ndx['bb_std'])

# Rate of Change
ndx['roc5'] = ((ndx['Close'] / ndx['Close'].shift(5)) - 1) * 100
ndx['roc20'] = ((ndx['Close'] / ndx['Close'].shift(20)) - 1) * 100

# BB days tracking
# Convert to numpy arrays to avoid pandas comparison issues
close_values = ndx['Close'].values
bb_upper_values = ndx['bb_upper'].values

# Count consecutive days above upper band
consecutive_days = []
count = 0
for i in range(len(close_values)):
    if not pd.isna(close_values[i]) and not pd.isna(bb_upper_values[i]):
        if close_values[i] > bb_upper_values[i]:
            count += 1
        else:
            count = 0
    else:
        count = 0
    consecutive_days.append(count)

ndx['bb_days_above'] = consecutive_days

# Get target date
date = "2021-07-15"
row = ndx.loc[date]

print("="*70)
print(f"Signals for {date}")
print("="*70)

# Extract scalar values
price = float(row['Close'])
ma20 = float(row['ma20'])
ma250 = float(row['ma250'])
bb_upper = float(row['bb_upper'])
bb_days_above = int(row['bb_days_above'])
roc5 = float(row['roc5'])
roc20 = float(row['roc20'])

ndx_vs_ma20 = ((price / ma20) - 1) * 100
ndx_vs_ma250 = ((price / ma250) - 1) * 100
bb_vs_upper = ((price / bb_upper) - 1) * 100

print(f"\nRaw Values:")
print(f"  NDX:      {price:.2f}")
print(f"  MA20:     {ma20:.2f}")
print(f"  MA250:    {ma250:.2f}")
print(f"  BB upper: {bb_upper:.2f}")

print(f"\nRelative Values:")
print(f"  NDX vs MA20:     {ndx_vs_ma20:+.2f}%")
print(f"  NDX vs MA250:    {ndx_vs_ma250:+.2f}%")
print(f"  NDX vs BB upper: {bb_vs_upper:+.2f}%")
print(f"  BB days above:   {bb_days_above}")
print(f"  ROC 5d:          {roc5:+.2f}%")
print(f"  ROC 20d:         {roc20:+.2f}%")

# System 1 check (RELAXED)
print(f"\n{'='*70}")
print("System 1 Check (Relaxed Thresholds)")
print("="*70)

c1 = ndx_vs_ma250 > 0.0
c2 = 0.0 <= ndx_vs_ma20 <= 10.0
c3 = -2.0 <= bb_vs_upper <= 4.0
c4 = bb_days_above >= 1
c5 = roc5 > 0.0
c6 = roc20 > 0.0

print(f"\nC1: NDX > 0% above MA250:    {ndx_vs_ma250:+7.2f}%  {'✓' if c1 else '✗'}")
print(f"C2: NDX 0-10% above MA20:    {ndx_vs_ma20:+7.2f}%  {'✓' if c2 else '✗'}")
print(f"C3: BB -2% to +4% of upper:  {bb_vs_upper:+7.2f}%  {'✓' if c3 else '✗'}")
print(f"C4: BB days >= 1:            {bb_days_above:7d}     {'✓' if c4 else '✗'}")
print(f"C5: ROC 5d > 0%:             {roc5:+7.2f}%  {'✓' if c5 else '✗'}")
print(f"C6: ROC 20d > 0%:            {roc20:+7.2f}%  {'✓' if c6 else '✗'}")

met = sum([c1, c2, c3, c4, c5, c6])
print(f"\n✅ Conditions met: {met}/6")

if met == 6:
    print("🎯 SYSTEM 1 FIRES!")
else:
    print(f"❌ System 1 silent (need {6-met} more)")

print("="*70)
