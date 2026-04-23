# risk/

## What This Folder Does
Controls how much of your portfolio to put into each trade.
This is what keeps you from blowing up your account.
Even if your signal is right, betting too much can ruin you.

## Files

### `position_sizer.py`
**Position Size Calculator**
Before every trade, this is called to determine the dollar amount to invest.

**How it works:**
- Starts with a base position size (e.g. 50% of portfolio)
- Then adjusts that size based on current market conditions:

**VIX Adjustment (Volatility Scaling)**
- VIX below 15 → full size (market is calm, trending)
- VIX 15–20    → 75% of full size
- VIX 20–25    → 50% of full size
- VIX above 25 → 25% of full size (very risky, reduce exposure)

**Confidence Adjustment**
- If combined strategy confidence is high → full size
- If signals are mixed/weak → smaller size

**Hard Limits (always enforced)**
- Never more than 50% of portfolio in a single position
- Never less than 10% (not worth trading below this)
- Always keeps some cash buffer for fees/margin

**Functions:**
- `get_position_size(portfolio_value, vix, confidence)` → returns dollar amount
- `get_share_count(dollar_amount, symbol_price)` → converts dollars to shares
- `check_circuit_breaker(portfolio_value, peak_value)` → halts trading if drawdown exceeds 20%
