#!/usr/bin/env python3
"""
Analyze System 1 conditions across multiple significant dates
"""
import pandas as pd
import yfinance as yf

print("Downloading NDX data for 2020-2022...")
ndx = yf.download("^NDX", start="2020-01-01", end="2022-12-31", progress=False)

if isinstance(ndx.columns, pd.MultiIndex):
    ndx.columns = ndx.columns.droplevel(1)

# Calculate indicators
ndx['ma20'] = ndx['Close'].rolling(20).mean()
ndx['ma250'] = ndx['Close'].rolling(250).mean()
ndx['bb_mid'] = ndx['Close'].rolling(20).mean()
ndx['bb_std'] = ndx['Close'].rolling(20).std()
ndx['bb_upper'] = ndx['bb_mid'] + (2 * ndx['bb_std'])
ndx['bb_lower'] = ndx['bb_mid'] - (2 * ndx['bb_std'])
ndx['roc5'] = ((ndx['Close'] / ndx['Close'].shift(5)) - 1) * 100
ndx['roc20'] = ((ndx['Close'] / ndx['Close'].shift(20)) - 1) * 100

# BB days tracking
close_values = ndx['Close'].values
bb_upper_values = ndx['bb_upper'].values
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

def check_conditions(date_str):
    """Check System 1 conditions for a specific date"""
    try:
        row = ndx.loc[date_str]
        price = float(row['Close'])
        ma20 = float(row['ma20'])
        ma250 = float(row['ma250'])
        bb_upper = float(row['bb_upper'])
        bb_days = int(row['bb_days_above'])
        roc5 = float(row['roc5'])
        roc20 = float(row['roc20'])
        
        ndx_vs_ma20 = ((price / ma20) - 1) * 100
        ndx_vs_ma250 = ((price / ma250) - 1) * 100
        bb_vs_upper = ((price / bb_upper) - 1) * 100
        
        c1 = ndx_vs_ma250 > 0.0
        c2 = 0.0 <= ndx_vs_ma20 <= 10.0
        c3 = -2.0 <= bb_vs_upper <= 4.0
        c4 = bb_days >= 1
        c5 = roc5 > 0.0
        c6 = roc20 > 0.0
        
        met = sum([c1, c2, c3, c4, c5, c6])
        
        return {
            'date': date_str,
            'price': price,
            'ndx_vs_ma20': ndx_vs_ma20,
            'ndx_vs_ma250': ndx_vs_ma250,
            'bb_vs_upper': bb_vs_upper,
            'bb_days': bb_days,
            'roc5': roc5,
            'roc20': roc20,
            'c1': c1, 'c2': c2, 'c3': c3, 'c4': c4, 'c5': c5, 'c6': c6,
            'met': met
        }
    except:
        return None

# Test key dates
dates_to_check = [
    ("2021-07-15", "Mid 2021 bull market"),
    ("2020-08-15", "Peak COVID recovery rally"),
    ("2021-11-15", "Market near all-time highs"),
    ("2020-12-15", "End of year rally"),
    ("2021-03-15", "Q1 2021 strength"),
]

print("\n" + "="*80)
print("SYSTEM 1 ANALYSIS - KEY DATES IN BULL MARKET")
print("="*80)

for date_str, description in dates_to_check:
    result = check_conditions(date_str)
    if result:
        print(f"\n{date_str} - {description}")
        print(f"  Price: ${result['price']:.2f}")
        print(f"  NDX vs MA20: {result['ndx_vs_ma20']:+.2f}%  {'✓' if result['c2'] else '✗'}")
        print(f"  NDX vs MA250: {result['ndx_vs_ma250']:+.2f}%  {'✓' if result['c1'] else '✗'}")
        print(f"  BB vs upper: {result['bb_vs_upper']:+.2f}%  {'✓' if result['c3'] else '✗'}")
        print(f"  BB days: {result['bb_days']}  {'✓' if result['c4'] else '✗'}")
        print(f"  ROC 5d: {result['roc5']:+.2f}%  {'✓' if result['c5'] else '✗'}")
        print(f"  ROC 20d: {result['roc20']:+.2f}%  {'✓' if result['c6'] else '✗'}")
        print(f"  → Conditions met: {result['met']}/6")

# Find best days in the period
print("\n" + "="*80)
print("SEARCHING FOR BEST MATCHING DAYS (5/6 or 6/6 conditions)")
print("="*80)

best_matches = []
for date in ndx.index[250:]:  # Skip first 250 days (need MA250)
    result = check_conditions(date.strftime('%Y-%m-%d'))
    if result and result['met'] >= 5:
        best_matches.append(result)

if best_matches:
    print(f"\nFound {len(best_matches)} days with 5+ conditions met:\n")
    for match in best_matches[:10]:  # Show top 10
        print(f"  {match['date']}: {match['met']}/6 conditions (Price: ${match['price']:.2f})")
else:
    print("\n❌ NO DAYS found with 5+ conditions met in 2020-2022!")
    print("\nLooking for days with 4/6 conditions...")
    
    four_match = []
    for date in ndx.index[250:]:
        result = check_conditions(date.strftime('%Y-%m-%d'))
        if result and result['met'] == 4:
            four_match.append(result)
    
    print(f"Found {len(four_match)} days with 4/6 conditions")
    if len(four_match) > 0:
        print("Sample dates with 4/6 conditions:")
        for match in four_match[:5]:
            print(f"  {match['date']}: Price ${match['price']:.2f}")
            failed = []
            if not match['c1']: failed.append("MA250")
            if not match['c2']: failed.append("MA20")
            if not match['c3']: failed.append("BB position")
            if not match['c4']: failed.append("BB days")
            if not match['c5']: failed.append("ROC5")
            if not match['c6']: failed.append("ROC20")
            print(f"    Failed: {', '.join(failed)}")

print("\n" + "="*80)
