# trading-bot

## What This Project Does
An automated trading bot that trades TQQQ and SQQQ based on systematic signals. 
It can backtest strategies on historical data, paper trade on Alpaca, and deploy 
to AWS Lambda for fully automated live trading.

## Folder Structure
```
trading-bot/
├── strategies/       → Your trading logic lives here
├── backtesting/      → Test strategies on historical data
├── broker/           → Connects to Alpaca and places trades
├── risk/             → Controls how much to buy/sell
├── data/             → Fetches market data (prices, VIX, MAs)
├── notifications/    → Sends you alerts when trades happen
├── config.py         → All settings in one place
├── runner.py         → Run locally (backtest or paper trade)
├── lambda_handler.py → AWS Lambda entry point for live trading
├── requirements.txt  → Python dependencies
└── .env              → Your API keys (never commit this)
```

## How to Run
```bash
# Backtest a single strategy
python runner.py --backtest --strategy ma_crossover

# Backtest all strategies combined
python runner.py --backtest --strategy combined

# Start paper trading
python runner.py --paper

# Paper trade a specific strategy
python runner.py --paper --strategy vix_regime
```

## Workflow
1. Write a new strategy in `strategies/`
2. Backtest it with `runner.py --backtest`
3. Paper trade it with `runner.py --paper`
4. Deploy `lambda_handler.py` to AWS for live trading
