"""
Check exact signal values for a specific date (2021-07-15)
This was during the bull market and should show why System 1 never fired
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

import pandas as pd
import yfinance as yf
from datetime import datetime
from data.fetcher import get_signals_data_for_date

print("Downloading NDX and VIX data...")
print("="*80)

# Download data covering the period we need
# Need extra history for MA250 calculation
start_date = "2020-01-01"
end_date = "2021-12-31"

ndx_ticker = yf.Ticker("^NDX")
ndx_df = ndx_ticker.history(start=start_date, end=end_date)

vix_ticker = yf.Ticker("^VIX")
vix_df = vix_ticker.history(start=start_date, end=end_date)

print(f"Downloaded {len(ndx_df)} days of NDX data")
print(f"Downloaded {len(vix_df)} days of VIX data")

# Check the specific date
target_date = "2021-07-15"
print(f"\n{'='*80}")
print(f"Checking signals for: {target_date}")
print(f"{'='*80}\n")

signals = get_signals_data_for_date(ndx_df, target_date, vix_df)

print(f"NDX price:            {signals['ndx_price']:.2f}")
print(f"MA20:                 {signals['ma20']:.2f}  → NDX vs MA20:  {signals['ndx_vs_ma20_pct']:+.2f}%")
print(f"MA250:                {signals['ma250']:.2f}  → NDX vs MA250: {signals['ndx_vs_ma250_pct']:+.2f}%")
print(f"BB upper:             {signals['bb_upper']:.2f}  → NDX vs BB upper: {signals['bb_vs_upper_pct']:+.2f}%")
print(f"BB lower:             {signals['bb_lower']:.2f}  → NDX vs BB lower: {signals['bb_vs_lower_pct']:+.2f}%")
print(f"BB days above upper:  {signals['bb_days_above_upper']}")
print(f"BB days below lower:  {signals['bb_days_below_lower']}")
print(f"ROC 5d:               {signals['roc_5d']:+.2f}%")
print(f"ROC 20d:              {signals['roc_20d']:+.2f}%")
print(f"VIX:                  {signals['vix']:.2f}")

# Check System 1 conditions (RELAXED thresholds)
print(f"\n{'='*80}")
print("System 1 Momentum Long - Condition Check (RELAXED)")
print(f"{'='*80}\n")

c1 = signals['ndx_vs_ma250_pct'] > 0.0
c2 = 0.0 <= signals['ndx_vs_ma20_pct'] <= 10.0
c3 = -2.0 <= signals['bb_vs_upper_pct'] <= 4.0
c4 = signals['bb_days_above_upper'] >= 1
c5 = signals['roc_5d'] > 0.0
c6 = signals['roc_20d'] > 0.0

print(f"C1: NDX > 0% above MA250     {signals['ndx_vs_ma250_pct']:+7.2f}%  {'✓ PASS' if c1 else '✗ FAIL'}")
print(f"C2: NDX 0-10% above MA20     {signals['ndx_vs_ma20_pct']:+7.2f}%  {'✓ PASS' if c2 else '✗ FAIL'}")
print(f"C3: BB -2% to +4% of upper   {signals['bb_vs_upper_pct']:+7.2f}%  {'✓ PASS' if c3 else '✗ FAIL'}")
print(f"C4: BB days >= 1             {signals['bb_days_above_upper']:7d}     {'✓ PASS' if c4 else '✗ FAIL'}")
print(f"C5: ROC 5d > 0%              {signals['roc_5d']:+7.2f}%  {'✓ PASS' if c5 else '✗ FAIL'}")
print(f"C6: ROC 20d > 0%             {signals['roc_20d']:+7.2f}%  {'✓ PASS' if c6 else '✗ FAIL'}")

conditions_met = sum([c1, c2, c3, c4, c5, c6])
print(f"\n{'='*80}")
print(f"CONDITIONS MET: {conditions_met}/6")
print(f"{'='*80}")

if conditions_met == 6:
    print("✅ SYSTEM 1 WOULD FIRE ON THIS DATE!")
else:
    print(f"❌ System 1 would NOT fire (missing {6-conditions_met} conditions)")
    print("\nFailed conditions:")
    if not c1:
        print(f"  - NDX not above MA250 (need >0%, got {signals['ndx_vs_ma250_pct']:+.2f}%)")
    if not c2:
        print(f"  - NDX not 0-10% above MA20 (got {signals['ndx_vs_ma20_pct']:+.2f}%)")
    if not c3:
        print(f"  - BB position not -2% to +4% of upper (got {signals['bb_vs_upper_pct']:+.2f}%)")
    if not c4:
        print(f"  - BB days above upper < 1 (got {signals['bb_days_above_upper']})")
    if not c5:
        print(f"  - ROC 5d not positive (got {signals['roc_5d']:+.2f}%)")
    if not c6:
        print(f"  - ROC 20d not positive (got {signals['roc_20d']:+.2f}%)")

# Also check System 1 with ORIGINAL strict thresholds for comparison
print(f"\n{'='*80}")
print("System 1 Momentum Long - Condition Check (ORIGINAL STRICT)")
print(f"{'='*80}\n")

c1_strict = signals['ndx_vs_ma250_pct'] > 5.0
c2_strict = 1.0 <= signals['ndx_vs_ma20_pct'] <= 6.0
c3_strict = 0.0 <= signals['bb_vs_upper_pct'] <= 2.0
c4_strict = signals['bb_days_above_upper'] >= 3
c5_strict = signals['roc_5d'] > 1.0
c6_strict = signals['roc_20d'] > 3.0

print(f"C1: NDX > 5% above MA250     {signals['ndx_vs_ma250_pct']:+7.2f}%  {'✓ PASS' if c1_strict else '✗ FAIL'}")
print(f"C2: NDX 1-6% above MA20      {signals['ndx_vs_ma20_pct']:+7.2f}%  {'✓ PASS' if c2_strict else '✗ FAIL'}")
print(f"C3: BB 0-2% below upper      {signals['bb_vs_upper_pct']:+7.2f}%  {'✓ PASS' if c3_strict else '✗ FAIL'}")
print(f"C4: BB days >= 3             {signals['bb_days_above_upper']:7d}     {'✓ PASS' if c4_strict else '✗ FAIL'}")
print(f"C5: ROC 5d > 1%              {signals['roc_5d']:+7.2f}%  {'✓ PASS' if c5_strict else '✗ FAIL'}")
print(f"C6: ROC 20d > 3%             {signals['roc_20d']:+7.2f}%  {'✓ PASS' if c6_strict else '✗ FAIL'}")

conditions_met_strict = sum([c1_strict, c2_strict, c3_strict, c4_strict, c5_strict, c6_strict])
print(f"\n{'='*80}")
print(f"CONDITIONS MET (STRICT): {conditions_met_strict}/6")
print(f"{'='*80}")
