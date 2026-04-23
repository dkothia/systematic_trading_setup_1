# strategies/

## What This Folder Does
Every trading strategy lives here. Each strategy looks at market data 
and produces one of three signals: **TQQQ**, **SQQQ**, or **CASH**.

You can run strategies individually or combine them together.

## Files

### `base_strategy.py`
The blueprint that every strategy must follow. Defines the rules:
- Every strategy MUST have a `generate_signal()` method
- Every strategy MUST return "TQQQ", "SQQQ", or "CASH"
- Every strategy MUST have a `get_confidence()` score (0.0 to 1.0)
- This confidence score is used when combining strategies together

### `ma_crossover.py`
**Moving Average Crossover Strategy**
- Looks at QQQ's price vs its 200-day moving average
- If QQQ price is ABOVE the 200 MA → signal is TQQQ (bullish, go long)
- If QQQ price is BELOW the 200 MA → signal is SQQQ (bearish, go short)
- Simple, time-tested, works well in trending markets
- Struggles in choppy/sideways markets

### `vix_regime.py`
**VIX Volatility Regime Strategy**
- Looks at the VIX (fear index) to determine market conditions
- VIX below 20 → signal is TQQQ (calm market, uptrend likely)
- VIX above 30 → signal is SQQQ (panic/crash mode)
- VIX between 20-30 → signal is CASH (uncertain, stay out)
- Complements MA crossover by adding volatility awareness

### `combined.py`
**Multi-Strategy Aggregator**
- Loads all active strategies from config.py
- Asks each strategy for its signal AND confidence score
- Tallies up the votes weighted by confidence
- If majority says TQQQ → buy TQQQ
- If majority says SQQQ → buy SQQQ
- If split/uncertain → go to CASH (never trade when signals conflict)
- This is the recommended mode for live trading

## How to Add a New Strategy
1. Create a new file e.g. `rsi_strategy.py`
2. Import and extend `BaseStrategy` from `base_strategy.py`
3. Implement `generate_signal()` with your logic
4. Add it to `ACTIVE_STRATEGIES` in `config.py`
5. It will automatically be included in combined mode
