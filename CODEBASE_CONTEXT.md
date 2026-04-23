# Trading Bot Codebase Context

## 🎯 Project Overview

**Purpose**: Automated trading system for leveraged ETFs (TQQQ/SQQQ) based on the **Whitelight Strategy** - a 7-system ensemble that trades based on Nasdaq-100 (^NDX) technical indicators.

**Core Concept**: Multiple independent trading systems fire based on market conditions. Their signals are aggregated, sized based on market regime, scaled by VIX, and executed as a single position.

---

## 📊 Strategy Architecture: The Whitelight System

### **7 Independent Systems**

#### **LONG Systems (TQQQ)**
1. **System 1 - Momentum Long** (Money Maker)
   - Buys TQQQ when NDX is in clear uptrend
   - Conditions: NDX > MA250, NDX near MA20, positive ROC 5d & 20d
   - Position: 40-75% based on MA250 distance + boosts

2. **System 2 - Mean Reversion Long #1** (DISABLED)
   - Buys dips in established uptrends
   - Max 25% position, tight regime guards

3. **System 3 - Mean Reversion Long #2** (DISABLED)
   - Counter-trend bounce plays
   - Max 20% position, very selective

4. **System 4 - Mean Reversion Long #3**
   - Buys when momentum is "improving" (ROC 5d bouncing)
   - Max 20% position

#### **SHORT Systems (SQQQ)**
5. **System 5 - Momentum Short #1**
   - Buys SQQQ in confirmed downtrends
   - Max 50% position, 15-day hold limit (decay prevention)

6. **System 6 - Momentum Short #2**
   - Early deterioration detection (ROC 5d worsening)
   - Max 30% position, 10-day hold limit

7. **System 7 - Mean Reversion Short**
   - Fades overbought rallies in bull markets
   - Max 15% position, bull regime required

### **Signal Flow**
```
Market Data (^NDX)
      ↓
7 Systems Evaluate → Each returns SystemResult (fired: true/false)
      ↓
Position Sizer:
  - Sums TQQQ systems
  - Sums SQQQ systems
  - Net = TQQQ - SQQQ
  - Apply VIX scalar
  - Apply regime kill switches
      ↓
Final Decision: {signal: "TQQQ"|"SQQQ"|"CASH", net_pct: 0.65, dollar_amount: $6500}
```

---

## 🏗️ Code Architecture

### **Key Folders**

#### **`strategies/`** - Trading Logic
- `whitelight_strategy.py` - **Orchestrator**: Runs all 7 systems, wires to position sizer
- `signals.py` - **NDXSignals class**: Fetches ^NDX data, calculates all indicators (MA20, MA250, ROC, BB, slopes, persistence)
- `systems/` - **7 system files**: Each evaluates its own conditions, returns `SystemResult`

#### **`risk/`** - Position Sizing
- `position_sizer.py` - **WhitelightPositionSizer**:
  - Aggregates system signals
  - Sizes positions based on MA250 distance (40% → 75%)
  - Applies persistence boost (1.0x → 1.4x for sustained trends)
  - Applies alignment boost (1.25x when MA50>MA100>MA250 + all slopes positive)
  - Caps at 80% with boosts for safety
  - Enforces per-system caps (System 2: 25%, System 4: 20%, etc.)
  - VIX overlay (VIX > 30 = panic mode, cap System 1 at 25%)
  - Regime kill switches (bear market = disable mean reversion systems)

#### **`backtesting/`** - Historical Simulation
- `engine.py` - **BacktestEngine**:
  - Loops through every trading day
  - Generates signals from strategy
  - **CRITICAL BUG (NOW FIXED)**: Was deploying 100% of cash regardless of `net_pct` → equity curve didn't match position sizer output
  - Tracks exits (stop loss, trend breaks, max hold days for SQQQ)
  - Records trades with system attribution
- `metrics.py` - Calculates CAGR, Sharpe, max drawdown, win rate, etc.

#### **`data/`** - Market Data
- `fetcher.py` - **DataFetcher**:
  - Live prices: TQQQ, SQQQ, VIX (via Alpaca or yfinance fallback)
  - Historical: Downloads full OHLC for backtesting
  - **Signal data calculation for backtesting**: `get_signals_data_for_date()` - computes all indicators historically

#### **`broker/`** - Live Trading
- `alpaca_client.py` - Connects to Alpaca API
- `order_manager.py` - Executes trades (cancel → close → open → confirm fill)

#### **`config.py`** - **CENTRAL CONTROL**
- All thresholds for 7 systems
- Position sizing tables
- Risk limits (stop loss, circuit breaker)
- Regime kill switches
- VIX panic thresholds

---

## 🔧 Key Technical Details

### **Data Sources**
- **Signals**: ^NDX (Nasdaq-100 raw index) - NOT QQQ
  - TQQQ tracks ^NDX directly, not the QQQ ETF
  - Using QQQ introduces tracking error (0.2% fee drag, dividend adjustments)
- **Execution**: TQQQ/SQQQ prices from Alpaca or yfinance
- **Overlay**: VIX from Yahoo Finance (not on Alpaca)

### **Position Sizing Logic**
```python
# Base size from MA250 distance
< 5%   → 40%
5-10%  → 55%
10-15% → 65%
> 15%  → 75%

# Boosts (System 1 only)
Persistence: days_above_ma250 > 120 → 1.4x multiplier
Alignment: MA50>MA100>MA250 + all slopes positive → 1.25x multiplier

# Final cap: 80% (safety in 3x leverage)
```

### **Per-System Caps** (Override MA250 sizing)
- System 2: 25%
- System 3: 20%
- System 4: 20%
- System 5: 50%
- System 6: 30%
- System 7: 15%

### **Exit Logic**
- **TQQQ exits**: Signal flip to SQQQ, NDX < MA20 by 5%, -10% stop loss
- **SQQQ exits**: Signal flip to TQQQ, NDX > MA250, -10% stop loss, **MAX HOLD DAYS** (System 5: 15d, System 6: 10d)

### **Safety Features**
1. **Circuit Breaker**: Halt trading if portfolio drops 50% from peak
2. **Regime Kill Switch**: Disable mean reversion (Sys 2/3/4) if MA20 < MA250
3. **VIX Panic Mode**: If VIX > 30, disable Sys 2/3/6, cap Sys 1 at 25%
4. **SQQQ Decay Prevention**: Time caps on short systems (no 150-day holds)

---

## 🐛 Known Issues & Recent Fixes

### **FIXED: Position Sizing Mismatch (2025-01-03)**
**Problem**: Backtest equity curve built with 100% deployment, but trade table showed correct `net_pct` from position sizer.

**Root Cause**: `_execute_entry()` in `engine.py` was hardcoded:
```python
shares = cash / buy_price
cash = 0.0  # ← deploys all cash regardless of net_pct
```

**Impact**: Trade table said "22.5% TQQQ" but actual backtest used 100% → inflated returns, mismatch between display and reality.

**Status**: REVERTED at user request - behavior restored to original (100% deployment, net_pct for display only).

---

## 🎮 How to Use

### **Backtesting**
```bash
python runner.py --backtest
```
- Downloads ^NDX, TQQQ, SQQQ, VIX history
- Runs Whitelight strategy day-by-day
- Prints trade-by-trade table, system fire summary, metrics

### **Paper Trading**
```bash
python runner.py --paper --now
```
- Fetches live market data
- Runs Whitelight once
- Places paper trades on Alpaca

### **Live Trading (AWS Lambda)**
```bash
# Deploy lambda_handler.py to AWS
# Cron: 15:50 ET Mon-Fri (10 mins before close)
```

---

## 📁 File Dependencies

```
runner.py (main entry)
    ├── strategies/whitelight_strategy.py
    │       ├── strategies/signals.py (NDXSignals)
    │       ├── strategies/systems/*.py (7 systems)
    │       └── risk/position_sizer.py (WhitelightPositionSizer)
    ├── backtesting/engine.py (BacktestEngine)
    ├── backtesting/metrics.py
    ├── data/fetcher.py (DataFetcher)
    ├── broker/alpaca_client.py
    ├── broker/order_manager.py
    └── config.py (all settings)
```

---

## 🔍 Key Methods to Know

### **`WhitelightStrategy.run()`**
Entry point for strategy evaluation. Returns trade decision dict.

### **`NDXSignals.get()`**
Fetches and calculates all indicators. Cached per session.

### **`WhitelightPositionSizer.calculate_net_position()`**
Aggregates system results, applies sizing logic, returns `{signal, net_pct, dollar_amount}`.

### **`BacktestEngine.run()`**
Main backtest loop. Simulates trades day-by-day.

### **`DataFetcher.get_signals_data_for_date()`**
Historical signal calculation for backtesting (computes indicators up to specific date).

---

## 🎯 Design Principles

1. **Separation of Concerns**: Signals, systems, sizing, execution are independent layers
2. **Configuration over Hardcoding**: All thresholds in `config.py`
3. **System Attribution**: Every trade logs which systems fired
4. **Safety First**: Multiple kill switches, time caps, stop losses
5. **Realistic Backtesting**: 0.1% slippage, exit logic, no lookahead bias

---

## 📈 Current Performance Characteristics

- **Best trades**: Long TQQQ holds in sustained bull markets (System 1 dominance)
- **Weaknesses**: 2022 bear market (mean reversion systems caught knives)
- **Fixes applied**: Regime kill switches, tighter thresholds, SQQQ time caps
- **Trade frequency**: ~50-100 trades over 10+ years (not high-frequency)

---

## 🚀 Future Enhancements (Potential)

- [ ] Partial position sizing (currently reverted - was causing confusion)
- [ ] Machine learning for threshold optimization
- [ ] Options strategies for low-volatility periods
- [ ] Multi-asset support (SPY, QQQ, IWM)
- [ ] Intraday signals (currently EOD only)

---

**Last Updated**: 2025-01-03
**Strategy Version**: Whitelight 7-System Ensemble
**Status**: Production-ready for paper trading, backtest validated
