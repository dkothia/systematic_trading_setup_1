# data/

## What This Folder Does
The single source of truth for all market data.
Every strategy and the backtesting engine gets data from here —
never directly from yfinance or Alpaca themselves.
This makes it easy to swap data sources later without rewriting strategies.

## Files

### `fetcher.py`
**Market Data Fetcher**

Provides clean, ready-to-use data to the rest of the system.

**For Backtesting (uses yfinance — free, historical):**
- `get_historical_data(symbol, start, end)` → full OHLCV DataFrame
- `get_qqq_history(period="2y")` → QQQ price history for signal calculation
- `get_tqqq_history(period="2y")` → TQQQ price history
- `get_sqqq_history(period="2y")` → SQQQ price history

**For Live/Paper Trading (uses Alpaca market data):**
- `get_latest_price(symbol)` → current price of TQQQ or SQQQ
- `get_qqq_moving_averages()` → returns 50MA and 200MA values for QQQ
- `get_vix()` → current VIX value (fetched from Yahoo Finance ^VIX)

**Calculated Fields (computed here, used everywhere):**
- `get_signals_data()` → returns a dict with all values strategies need:
  ```python
  {
    "qqq_price": 485.23,
    "qqq_ma50":  471.10,
    "qqq_ma200": 445.82,
    "vix":       18.4,
    "above_ma200": True,
    "above_ma50":  True
  }
  ```

## Data Sources Used
- **yfinance** → free historical data (backtesting)
- **Alpaca Market Data API** → real-time prices (live trading)
- **Yahoo Finance ^VIX** → VIX index (both modes)
