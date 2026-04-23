# broker/

## What This Folder Does
Everything that talks to Alpaca lives here. This is the only folder 
that actually touches real/paper money. The rest of the code just 
produces signals — this folder acts on them.

## Files

### `alpaca_client.py`
**Alpaca Connection Manager**
- Reads your API keys from the .env file
- Creates and returns an authenticated Alpaca API client
- Handles both paper trading and live trading URLs
  - Paper: `https://paper-api.alpaca.markets`
  - Live:  `https://api.alpaca.markets`
- Switching between paper and live is one line in config.py
- Functions:
  - `connect()` → returns authenticated client
  - `get_portfolio_value()` → how much your account is worth right now
  - `get_current_position()` → what you currently hold (TQQQ, SQQQ, or CASH)
  - `get_account_info()` → buying power, equity, etc.

### `order_manager.py`
**Trade Executor**
- Takes signals from strategies and turns them into actual orders
- Always closes existing position BEFORE opening a new one
- Never holds TQQQ and SQQQ at the same time
- Functions:
  - `execute_signal(signal)` → main function, handles full rotation
  - `buy(symbol, dollar_amount)` → places a market buy order
  - `sell_all(symbol)` → closes entire position in a symbol
  - `close_all_positions()` → liquidates everything (used for CASH signal)
  - `check_stop_loss()` → checks if any position hit the stop loss threshold
  - `cancel_pending_orders()` → cancels any unfilled orders

## How a Trade Happens
```
Signal: "TQQQ"
    → check current position (e.g. currently holding SQQQ)
    → sell all SQQQ at market price
    → wait for fill confirmation
    → calculate position size (from risk/position_sizer.py)
    → buy TQQQ with calculated dollar amount
    → log the trade (via notifications/alerts.py)
```
