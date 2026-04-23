"""
Test signal calculation on a specific date
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

import yfinance as yf
import pandas as pd
from data.fetcher import DataFetcher
from strategies.systems.system1_momentum_long import System1MomentumLong

# Download minimal data
print("Downloading NDX...")
ndx_df = yf.download("^NDX", start="2023-01-01", end="2024-03-01", auto_adjust=True, progress=False)
vix_df = yf.download("^VIX", start="2023-01-01", end="2024-03-01", auto_adjust=True, progress=False)
if isinstance(vix_df.columns, pd.MultiIndex):
    vix_df.columns = vix_df.columns.get_level_values(0)
vix_df = vix_df[["Close"]].rename(columns={"Close": "vix"})

fetcher = DataFetcher()

# Pick a date in mid-2023
test_date = pd.Timestamp("2023-07-15")
print(f"\nTesting signals for {test_date.date()}...\n")

signals = fetcher.get_signals_data_for_date(ndx_df, test_date, vix_df)

print("Signal values:")
for key, val in signals.items():
    print(f"  {key:25s}: {val}")

print("\nSystem 1 (Momentum Long) evaluation:")
system1 = System1MomentumLong()
result = system1.evaluate(signals)
print(f"  Fired: {result.fired}")
print(f"  Reason: {result.reason}")
