"""
Near-Miss Diagnostic for Whitelight Systems
Shows how close each system gets to firing on each date
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

import yfinance as yf
import pandas as pd
from data.fetcher import DataFetcher
from strategies.systems.system1_momentum_long import System1MomentumLong
from strategies.systems.system2_mean_rev_long1 import System2MeanRevLong1
from strategies.systems.system3_mean_rev_long2 import System3MeanRevLong2
from strategies.systems.system4_mean_rev_long3 import System4MeanRevLong3
from strategies.systems.system5_momentum_short1 import System5MomentumShort1
from strategies.systems.system6_momentum_short2 import System6MomentumShort2
from strategies.systems.system7_mean_rev_short import System7MeanRevShort

# Test period: 2020-2021 (strong bull market - System 1's ideal environment)
print("="*80)
print("WHITELIGHT NEAR-MISS DIAGNOSTIC")
print("Period: 2020-2021 (Bull Market - System 1 should fire here if anywhere)")
print("="*80)

# Download data
print("\nDownloading NDX and VIX data...")
ndx_df = yf.download("^NDX", start="2019-01-01", end="2022-01-01", auto_adjust=True, progress=False)
vix_df = yf.download("^VIX", start="2019-01-01", end="2022-01-01", auto_adjust=True, progress=False)
if isinstance(vix_df.columns, pd.MultiIndex):
    vix_df.columns = vix_df.columns.get_level_values(0)
vix_df = vix_df[["Close"]].rename(columns={"Close": "vix"})

fetcher = DataFetcher()

# Initialize all 7 systems
systems = [
    System1MomentumLong(),
    System2MeanRevLong1(),
    System3MeanRevLong2(),
    System4MeanRevLong3(),
    System5MomentumShort1(),
    System6MomentumShort2(),
    System7MeanRevShort()
]

# Track statistics
system_stats = {i+1: {"conditions_met": [], "max_conditions": 0, "fired_count": 0} for i in range(7)}

print("\nAnalyzing 2020-2021 market conditions...")

# Only analyze 2020-2021 dates
dates_2020_2021 = [d for d in ndx_df.index if '2020' <= str(d) <= '2021']

for date in dates_2020_2021[250:]:  # Skip first 250 for MA250
    try:
        signals = fetcher.get_signals_data_for_date(ndx_df, date, vix_df)
        
        for i, system in enumerate(systems):
            system_id = i + 1
            
            # Manually check conditions for each system
            if system_id == 1:  # System 1 - Momentum Long
                c1 = signals['ndx_vs_ma250_pct'] > 0.0
                c2 = 0.0 <= signals['ndx_vs_ma20_pct'] <= 10.0
                c3 = -2.0 <= signals['bb_vs_upper_pct'] <= 4.0
                c4 = signals['bb_days_above_upper'] >= 1
                c5 = signals['roc_5d'] > 0.0
                c6 = signals['roc_20d'] > 0.0
                conditions = [c1, c2, c3, c4, c5, c6]
            
            elif system_id == 2:  # System 2 - Mean Rev Long #1
                c1 = True  # MA250 anywhere
                c2 = -10.0 <= signals['ndx_vs_ma20_pct'] <= -1.0
                c3 = -4.0 <= signals['bb_vs_lower_pct'] <= 2.0
                c4 = signals['roc_5d'] < -1.0
                c5 = signals['roc_20d'] < -2.0
                conditions = [c1, c2, c3, c4, c5]
            
            else:
                # For other systems, just use the evaluate result
                result = system.evaluate(signals)
                conditions = [result.fired]  # Just track if it fired
            
            conditions_met = sum(conditions)
            total_conditions = len(conditions)
            
            system_stats[system_id]["conditions_met"].append(conditions_met)
            system_stats[system_id]["max_conditions"] = max(
                system_stats[system_id]["max_conditions"],
                conditions_met
            )
            
            if conditions_met == total_conditions:
                system_stats[system_id]["fired_count"] += 1
                
    except Exception as e:
        pass

# Print results
print("\n" + "="*80)
print("RESULTS: How close did each system get to firing in 2020-2021?")
print("="*80)

for system_id in [1, 2]:  # Focus on Systems 1 and 2
    stats = system_stats[system_id]
    conditions_met = stats["conditions_met"]
    
    if system_id == 1:
        total = 6
        print(f"\nSystem 1 - Momentum Long (6 conditions required):")
    else:
        total = 5
        print(f"\nSystem 2 - Mean Rev Long #1 (5 conditions required):")
    
    print(f"  Fired: {stats['fired_count']} times out of {len(conditions_met)} days")
    print(f"  Best: {stats['max_conditions']}/{total} conditions met")
    
    # Distribution of conditions met
    distribution = {}
    for count in conditions_met:
        distribution[count] = distribution.get(count, 0) + 1
    
    print(f"  Distribution:")
    for count in sorted(distribution.keys(), reverse=True):
        pct = (distribution[count] / len(conditions_met)) * 100
        bar = "█" * int(pct / 2)
        print(f"    {count}/{total} conditions: {distribution[count]:4d} days ({pct:5.1f}%) {bar}")

print("\n" + "="*80)
print("INTERPRETATION:")
print("="*80)
print("If System 1 regularly gets 5/6 conditions → One threshold is the problem")
print("If System 1 only gets 2-3/6 conditions → Design fundamentally doesn't match market")
print("If System 1 fires 0 times in a bull market → Thresholds are too restrictive")
print("="*80)
