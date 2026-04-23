"""
Simple diagnostic - just check one day to see what's happening
"""
import sys
sys.path.insert(0, '/Users/dishantkothia/trading-bot')

from strategies.signals import NDXSignals
from strategies.systems.system1_momentum_long import System1MomentumLong

print("Testing current live market conditions...")
print("="*60)

# Get today's signals
signals_fetcher = NDXSignals()
signals = signals_fetcher.get(force_refresh=True)

print("\nCurrent Market State:")
print(f"  NDX vs MA250: {signals['ndx_vs_ma250_pct']:+.2f}%")
print(f"  NDX vs MA20:  {signals['ndx_vs_ma20_pct']:+.2f}%")
print(f"  BB vs upper:  {signals['bb_vs_upper_pct']:+.2f}%")
print(f"  BB days above: {signals['bb_days_above_upper']}")
print(f"  ROC 5d:       {signals['roc_5d']:+.2f}%")
print(f"  ROC 20d:      {signals['roc_20d']:+.2f}%")

print("\n" + "="*60)
print("System 1 Evaluation (Relaxed Thresholds):")
print("="*60)

# Check System 1 conditions manually
c1 = signals['ndx_vs_ma250_pct'] > 0.0
c2 = 0.0 <= signals['ndx_vs_ma20_pct'] <= 10.0
c3 = -2.0 <= signals['bb_vs_upper_pct'] <= 4.0
c4 = signals['bb_days_above_upper'] >= 1
c5 = signals['roc_5d'] > 0.0
c6 = signals['roc_20d'] > 0.0

print(f"  C1: NDX > 0% above MA250:     {signals['ndx_vs_ma250_pct']:+6.2f}%  {'✓' if c1 else '✗'}")
print(f"  C2: NDX 0-10% above MA20:     {signals['ndx_vs_ma20_pct']:+6.2f}%  {'✓' if c2 else '✗'}")
print(f"  C3: BB -2% to +4% of upper:   {signals['bb_vs_upper_pct']:+6.2f}%  {'✓' if c3 else '✗'}")
print(f"  C4: BB days >= 1:             {signals['bb_days_above_upper']:6d}    {'✓' if c4 else '✗'}")
print(f"  C5: ROC 5d > 0%:              {signals['roc_5d']:+6.2f}%  {'✓' if c5 else '✗'}")
print(f"  C6: ROC 20d > 0%:             {signals['roc_20d']:+6.2f}%  {'✓' if c6 else '✗'}")

conditions_met = sum([c1, c2, c3, c4, c5, c6])
print(f"\n  CONDITIONS MET: {conditions_met}/6")

if conditions_met == 6:
    print("  ✅ SYSTEM 1 WOULD FIRE!")
else:
    print(f"  ❌ System 1 silent (missing {6-conditions_met} conditions)")

# Now test with System 1 directly
print("\n" + "="*60)
print("Actual System 1 Evaluation:")
print("="*60)
system1 = System1MomentumLong()
result = system1.evaluate(signals)
print(f"  Fired: {result.fired}")
print(f"  Reason: {result.reason}")
