# notifications/

## What This Folder Does
Keeps you informed about everything the bot does.
Every trade, every signal, every error — you get notified.
You should never be surprised by what your bot did.

## Files

### `alerts.py`
**Notification & Logging System**

**Trade Notifications (sent every time a trade happens):**
- What signal was generated (TQQQ / SQQQ / CASH)
- What the bot bought or sold
- How many shares and at what price
- Current portfolio value after the trade
- Which strategies voted for what

Example alert:
```
🟢 TRADE EXECUTED - 2024-03-15 09:35 ET

Signal:     TQQQ
Action:     Sold 45 SQQQ @ $8.21 → Bought 12 TQQQ @ $52.14
Portfolio:  $5,847.22 (+2.3% today)
Reason:     MA Crossover (TQQQ, 0.8) + VIX Regime (TQQQ, 0.9)
```

**Notification Channels:**
- `send_email(subject, body)` → via Gmail SMTP or AWS SNS
- `send_sms(message)` → via AWS SNS (optional)
- `log_to_csv(trade_details)` → saves every trade to a local CSV file
- `log_to_console(message)` → always prints to terminal

**Daily Summary (sent every evening):**
- Portfolio value
- Today's return
- Current position
- Next day's signal preview

**Error Alerts:**
- If the bot crashes, you get an immediate alert
- If an order fails to fill, you get notified
- If the circuit breaker trips (20% drawdown), you get an urgent alert

**Log Files Created:**
- `logs/trades.csv` → every trade ever made
- `logs/signals.csv` → every signal generated (even if no trade)
- `logs/errors.log` → any errors or exceptions
