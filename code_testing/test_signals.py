"""
Quick test to see if signal calculation works
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

from strategies.signals import NDXSignals

print("Testing NDXSignals...")
signals_fetcher = NDXSignals()
signals = signals_fetcher.get(force_refresh=True)

print("\nToday's signals:")
for key, val in signals.items():
    print(f"  {key:25s}: {val}")

print("\n✅ Signal fetching works!")
