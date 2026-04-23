# backtesting/

## What This Folder Does
Tests your strategies against years of historical data BEFORE 
you risk any real money. Simulates exactly what would have happened 
if your strategy ran every day from a start date to an end date.

## Files

### `engine.py`
**The Backtesting Engine**
- Downloads historical QQQ, TQQQ, SQQQ data using yfinance
- Loops through every trading day in the date range
- On each day: runs your strategy to get a signal
- Simulates buying/selling based on that signal
- Tracks portfolio value day by day
- Accounts for:
  - Transaction costs (slippage ~0.1%)
  - Position sizing rules from risk/
  - Signal changes (only trades when signal changes, not every day)
- Returns a full results dictionary with all trade history

### `metrics.py`
**Performance Calculator**
After the engine runs, this file calculates how good (or bad) the strategy was:
- **Total Return** → did you make money overall?
- **Sharpe Ratio** → return vs risk (above 1.0 is good, above 2.0 is great)
- **Max Drawdown** → worst peak-to-trough loss (tells you worst case pain)
- **Win Rate** → % of trades that were profitable
- **Profit Factor** → total gains divided by total losses
- **CAGR** → Compound Annual Growth Rate
- Prints a clean summary table to the terminal
- Also compares your strategy vs just buying and holding QQQ

## Example Output
```
Strategy: MA Crossover + VIX Regime (Combined)
Period: 2015-01-01 to 2024-01-01
─────────────────────────────────────────
Total Return:     +284%
CAGR:             15.2%
Sharpe Ratio:     1.43
Max Drawdown:     -22.1%
Win Rate:         61%
Total Trades:     47
─────────────────────────────────────────
vs QQQ Buy&Hold:  +198%
Outperformance:   +86%
```
