"""
runner.py — Local entry point for backtesting and paper trading.

Usage:
    # Backtest default strategy (whitelight)
    python runner.py --backtest

    # Compare all strategies side by side
    python runner.py --compare

    # Start paper trading (runs at 9:35am ET every weekday)
    python runner.py --paper

    # Run paper trade once right now (useful for testing)
    python runner.py --paper --now
"""

import argparse
import schedule
import time
from datetime import datetime

import config
from data.fetcher import DataFetcher
from strategies.whitelight_strategy import WhitelightStrategy
from backtesting.engine import BacktestEngine
from backtesting.metrics import calculate_metrics, print_summary, compare_strategies
from broker.alpaca_client import AlpacaClient
from broker.order_manager import OrderManager
from risk.position_sizer import PositionSizer
from notifications.alerts import Alerts


# ─────────────────────────────────────────
# STRATEGY FACTORY
# ─────────────────────────────────────────

def get_strategy(name: str, disable_circuit_breaker: bool = False):
    """Return a strategy object by name string."""
    strategies = {
        "whitelight": WhitelightStrategy(
            circuit_breaker_pct=config.CIRCUIT_BREAKER_PCT,
            disable_circuit_breaker=disable_circuit_breaker
        ),
    }

    if name not in strategies:
        print(f"[Runner] Unknown strategy: '{name}'")
        print(f"[Runner] Available: {list(strategies.keys())}")
        raise ValueError(f"Strategy '{name}' not found.")

    return strategies[name]


# ─────────────────────────────────────────
# BACKTESTING
# ─────────────────────────────────────────

def run_backtest(strategy_name: str):
    """Run a backtest for a single strategy and print results."""
    print(f"\n[Runner] Starting backtest: {strategy_name}")

    # Disable circuit breaker for backtesting to avoid getting stuck
    strategy = get_strategy(strategy_name, disable_circuit_breaker=True)
    engine   = BacktestEngine(
        strategy=strategy,
        starting_capital=config.BACKTEST_CAPITAL
    )

    results = engine.run(
        start_date=config.BACKTEST_START,
        end_date=config.BACKTEST_END
    )

    metrics = calculate_metrics(results)
    print_summary(metrics)
    
    # Print compact trade-by-trade table with final portfolio value and end date
    if not results["trades"].empty:
        final_value = results["portfolio_values"]["value"].iloc[-1]
        engine._print_compact_trade_table(
            results["trades"], 
            results["starting_capital"], 
            final_value,
            results["end_date"]
        )
    
    # Print system summary at the very end
    if "system_stats" in results:
        engine._print_system_summary(results["system_stats"], results["total_days"])
    
    return results


def run_compare():
    """Backtest all strategies and print a side-by-side comparison."""
    print("\n[Runner] Comparing all strategies...\n")

    strategy_names = ["whitelight"]
    all_results    = []

    for name in strategy_names:
        print(f"\n── Running: {name} ──")
        # Disable circuit breaker for backtesting
        strategy = get_strategy(name, disable_circuit_breaker=True)
        engine   = BacktestEngine(
            strategy=strategy,
            starting_capital=config.BACKTEST_CAPITAL
        )
        results = engine.run(
            start_date=config.BACKTEST_START,
            end_date=config.BACKTEST_END
        )
        all_results.append(results)

    compare_strategies(all_results)


# ─────────────────────────────────────────
# PAPER / LIVE TRADING
# ─────────────────────────────────────────

def run_trading_cycle():
    """
    One full trading cycle:
      1. Fetch market data
      2. Check stop loss on current position
      3. Generate signal from strategy
      4. Execute trade if signal changed
      5. Send notifications

    This runs once per day at TRADE_TIME.
    """
    alerts = Alerts()
    print(f"\n[Runner] ══════════════════════════════════════")
    print(f"[Runner] Trading cycle started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"[Runner] ══════════════════════════════════════")

    try:
        # ── Setup ──────────────────────────────────────────────────
        client  = AlpacaClient()
        sizer   = PositionSizer(
            base_size=config.BASE_POSITION_SIZE,
            min_size=config.MIN_POSITION_SIZE,
            max_size=config.MAX_POSITION_SIZE,
            circuit_breaker_pct=config.CIRCUIT_BREAKER_PCT
        )
        manager = OrderManager(client, sizer)
        fetcher = DataFetcher(alpaca_client=client.market_data)
        strategy = get_strategy(config.ACTIVE_STRATEGY)

        client.print_account_summary()

        # ── Step 1: Stop loss check ────────────────────────────────
        stop_result = manager.check_stop_loss(stop_loss_pct=config.STOP_LOSS_PCT)
        if stop_result["action"] == "STOP_LOSS":
            print(f"[Runner] Stop loss triggered on {stop_result['symbol']}. Skipping signal.")
            alerts.error(
                Exception(f"Stop loss triggered: {stop_result}"),
                context="check_stop_loss"
            )
            return

        # ── Step 2: Fetch market data ──────────────────────────────
        signal_data = fetcher.get_signals_data()

        # ── Step 3: Generate signal ────────────────────────────────
        signal     = strategy.generate_signal(signal_data)
        confidence = strategy.get_confidence(signal_data)
        print(f"[Runner] Signal: {signal} | Confidence: {confidence:.2f}")

        # ── Step 4: Execute trade ──────────────────────────────────
        portfolio_value = client.get_portfolio_value()
        trade_result    = manager.execute_signal(signal, confidence)

        # ── Step 5: Notify ─────────────────────────────────────────
        holding = client.get_current_holding()

        if trade_result["status"] == "SUCCESS":
            alerts.trade_executed(trade_result, portfolio_value, signal_data)

        alerts.daily_summary(portfolio_value, signal, signal_data, holding)

        print(f"\n[Runner] Cycle complete. Holding: {holding}")

    except Exception as e:
        alerts.error(e, context="run_trading_cycle")
        print(f"[Runner] ❌ Error during trading cycle: {e}")


def start_paper_trading(run_now: bool = False):
    """
    Schedule the trading cycle to run at TRADE_TIME every weekday.
    Keeps the script alive with a loop.

    Args:
        run_now: if True, also runs one cycle immediately (for testing)
    """
    print(f"\n[Runner] Paper trading started.")
    print(f"[Runner] Strategy : {config.ACTIVE_STRATEGY}")
    print(f"[Runner] Trade at : {config.TRADE_TIME} ET, Mon–Fri")
    print(f"[Runner] Press Ctrl+C to stop.\n")

    if run_now:
        print("[Runner] Running one cycle now (--now flag detected)...")
        run_trading_cycle()

    # Schedule daily job
    schedule.every().monday.at(config.TRADE_TIME).do(run_trading_cycle)
    schedule.every().tuesday.at(config.TRADE_TIME).do(run_trading_cycle)
    schedule.every().wednesday.at(config.TRADE_TIME).do(run_trading_cycle)
    schedule.every().thursday.at(config.TRADE_TIME).do(run_trading_cycle)
    schedule.every().friday.at(config.TRADE_TIME).do(run_trading_cycle)

    print(f"[Runner] Next run: {schedule.next_run()}")

    while True:
        schedule.run_pending()
        time.sleep(30)   # check every 30 seconds


# ─────────────────────────────────────────
# CLI
# ─────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="TQQQ/SQQQ Automated Trading Bot",
        formatter_class=argparse.RawTextHelpFormatter
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--backtest", action="store_true", help="Run backtest on historical data")
    mode.add_argument("--compare",  action="store_true", help="Compare all strategies side by side")
    mode.add_argument("--paper",    action="store_true", help="Start paper trading (scheduled)")

    parser.add_argument(
        "--strategy",
        type=str,
        default="whitelight",
        help=(
            "Strategy to use:\n"
            "  whitelight            → Whitelight orchestrator (all 7 systems)\n"
        )
    )

    parser.add_argument(
        "--now",
        action="store_true",
        help="With --paper: run one cycle immediately before scheduling"
    )

    return parser.parse_args()


# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────

if __name__ == "__main__":
    args = parse_args()

    if args.backtest:
        run_backtest(args.strategy)

    elif args.compare:
        run_compare()

    elif args.paper:
        start_paper_trading(run_now=args.now)