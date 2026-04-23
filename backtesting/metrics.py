import pandas as pd
import numpy as np


def calculate_metrics(results: dict) -> dict:
    """
    Takes raw backtest results and calculates all performance metrics.

    Args:
        results: dict returned by BacktestEngine.run()

    Returns:
        dict of all computed metrics
    """
    portfolio = results["portfolio_values"]["value"]
    trades    = results["trades"]
    benchmark = results["benchmark"]["value"]

    # ── Returns ───────────────────────────────────────────────────
    total_return     = _total_return(portfolio)
    benchmark_return = _total_return(benchmark)
    daily_returns    = portfolio.pct_change().dropna()

    # ── Risk ──────────────────────────────────────────────────────
    sharpe      = _sharpe_ratio(daily_returns)
    max_dd      = _max_drawdown(portfolio)
    volatility  = float(daily_returns.std() * np.sqrt(252) * 100)  # annualized %

    # ── Time ──────────────────────────────────────────────────────
    start = portfolio.index[0]
    end   = portfolio.index[-1]
    years = (end - start).days / 365.25
    cagr  = _cagr(results["starting_capital"], float(portfolio.iloc[-1]), years)

    # ── Trade stats ───────────────────────────────────────────────
    num_trades = len(trades)
    win_rate, profit_factor = _trade_stats(trades, results["portfolio_values"])

    # ── Final values ──────────────────────────────────────────────
    final_value      = float(portfolio.iloc[-1])
    starting_capital = results["starting_capital"]

    return {
        # Returns
        "total_return":      total_return,
        "benchmark_return":  benchmark_return,
        "outperformance":    round(total_return - benchmark_return, 2),
        "cagr":              cagr,

        # Risk
        "sharpe_ratio":      sharpe,
        "max_drawdown":      max_dd,
        "volatility":        round(volatility, 2),

        # Trade stats
        "num_trades":        num_trades,
        "win_rate":          win_rate,
        "profit_factor":     profit_factor,

        # Portfolio
        "starting_capital":  starting_capital,
        "final_value":       round(final_value, 2),
        "total_profit":      round(final_value - starting_capital, 2),

        # Metadata
        "strategy_name":     results["strategy_name"],
        "start_date":        str(results["start_date"]),
        "end_date":          str(results["end_date"]),
        "years":             round(years, 1)
    }


def print_summary(metrics: dict):
    """
    Prints a clean, readable summary of backtest performance to the terminal.
    """
    sep = "─" * 50

    print(f"\n{'='*50}")
    print(f"  BACKTEST RESULTS")
    print(f"  Strategy : {metrics['strategy_name']}")
    print(f"  Period   : {metrics['start_date']} → {metrics['end_date']} ({metrics['years']} years)")
    print(f"{'='*50}")

    print(f"\n  💰 RETURNS")
    print(sep)
    print(f"  Starting Capital : ${metrics['starting_capital']:>12,.2f}")
    print(f"  Final Value      : ${metrics['final_value']:>12,.2f}")
    print(f"  Total Profit     : ${metrics['total_profit']:>12,.2f}")
    print(f"  Total Return     : {metrics['total_return']:>11.1f}%")
    print(f"  CAGR             : {metrics['cagr']:>11.1f}%")

    print(f"\n  📊 VS BENCHMARK (QQQ Buy & Hold)")
    print(sep)
    print(f"  Strategy Return  : {metrics['total_return']:>11.1f}%")
    print(f"  QQQ Return       : {metrics['benchmark_return']:>11.1f}%")
    outperf = metrics['outperformance']
    symbol = "✅" if outperf >= 0 else "❌"
    print(f"  Outperformance   : {outperf:>+11.1f}%  {symbol}")

    print(f"\n  ⚠️  RISK")
    print(sep)
    print(f"  Sharpe Ratio     : {metrics['sharpe_ratio']:>12.2f}  {'✅' if metrics['sharpe_ratio'] > 1 else '⚠️'}")
    print(f"  Max Drawdown     : {metrics['max_drawdown']:>11.1f}%")
    print(f"  Volatility (ann) : {metrics['volatility']:>11.1f}%")

    print(f"\n  🔁 TRADES")
    print(sep)
    print(f"  Total Transactions: {metrics['num_trades']:>11}")
    print(f"  Win Rate         : {metrics['win_rate']:>11.1f}%")
    print(f"  Profit Factor    : {metrics['profit_factor']:>12.2f}  {'✅' if metrics['profit_factor'] > 1.5 else '⚠️'}")

    print(f"\n{'='*50}\n")

    # Interpretation guide
    print("  📖 HOW TO READ THIS:")
    print("  Sharpe > 1.0  → good risk-adjusted return")
    print("  Sharpe > 2.0  → excellent")
    print("  Max Drawdown  → worst loss from peak (lower is better)")
    print("  Profit Factor → gains ÷ losses (above 1.5 is solid)")
    print("  Win Rate      → % of trades that were profitable")
    print(f"\n{'='*50}\n")


def compare_strategies(results_list: list):
    """
    Prints a side-by-side comparison table of multiple strategy backtests.

    Args:
        results_list: list of results dicts from BacktestEngine.run()

    Usage:
        results1 = engine1.run("2015-01-01", "2024-01-01")
        results2 = engine2.run("2015-01-01", "2024-01-01")
        compare_strategies([results1, results2])
    """
    all_metrics = [calculate_metrics(r) for r in results_list]

    print(f"\n{'='*80}")
    print(f"  STRATEGY COMPARISON")
    print(f"{'='*80}")

    # Header
    col_width = 18
    header = f"{'Metric':<22}" + "".join(f"{m['strategy_name'][:col_width]:>{col_width}}" for m in all_metrics)
    print(header)
    print("─" * len(header))

    # Rows
    rows = [
        ("Total Return (%)",   "total_return"),
        ("CAGR (%)",           "cagr"),
        ("Sharpe Ratio",       "sharpe_ratio"),
        ("Max Drawdown (%)",   "max_drawdown"),
        ("Volatility (%)",     "volatility"),
        ("Win Rate (%)",       "win_rate"),
        ("Profit Factor",      "profit_factor"),
        ("Num Trades",         "num_trades"),
        ("Final Value ($)",    "final_value"),
        ("vs QQQ (%)",         "outperformance"),
    ]

    for label, key in rows:
        row = f"  {label:<20}" + "".join(f"{m[key]:>{col_width}.2f}" if isinstance(m[key], float)
                                          else f"{m[key]:>{col_width}}" for m in all_metrics)
        print(row)

    print(f"{'='*80}\n")


# ─────────────────────────────────────────────────────────────
# PRIVATE CALCULATION HELPERS
# ─────────────────────────────────────────────────────────────

def _total_return(series: pd.Series) -> float:
    """Percentage return from first to last value."""
    start = float(series.dropna().iloc[0])
    end   = float(series.dropna().iloc[-1])
    return round(((end - start) / start) * 100, 2)


def _sharpe_ratio(daily_returns: pd.Series, risk_free_rate: float = 0.05) -> float:
    """
    Annualized Sharpe ratio.
    risk_free_rate: annual rate (default 5% = current T-bill rate)
    """
    daily_rf = risk_free_rate / 252
    excess   = daily_returns - daily_rf
    if excess.std() == 0:
        return 0.0
    sharpe = (excess.mean() / excess.std()) * np.sqrt(252)
    return round(float(sharpe), 2)


def _max_drawdown(portfolio: pd.Series) -> float:
    """
    Maximum peak-to-trough percentage loss.
    The worst case scenario — how much you lost from a peak.
    """
    rolling_max = portfolio.cummax()
    drawdowns   = (portfolio - rolling_max) / rolling_max * 100
    return round(float(drawdowns.min()), 2)


def _cagr(start_value: float, end_value: float, years: float) -> float:
    """Compound Annual Growth Rate."""
    if years <= 0 or start_value <= 0:
        return 0.0
    cagr = ((end_value / start_value) ** (1 / years) - 1) * 100
    return round(float(cagr), 2)


def _trade_stats(trades: pd.DataFrame, portfolio: pd.DataFrame) -> tuple:
    """
    Calculate win rate and profit factor from trade history.
    
    Note: This counts TRANSACTIONS (entries + exits), not round-trip trades.
    For round-trip count, filter to action == 'ENTRY' only.

    Returns:
        (win_rate %, profit_factor)
    """
    if trades.empty or len(trades) < 2:
        return (0.0, 0.0)

    gains  = []
    losses = []

    # Calculate P&L between consecutive transactions
    for i in range(1, len(trades)):
        val_before = trades.iloc[i - 1]["value"]
        val_after  = trades.iloc[i]["value"]
        pnl = val_after - val_before

        if pnl >= 0:
            gains.append(pnl)
        else:
            losses.append(abs(pnl))

    total_trades = len(gains) + len(losses)
    win_rate     = round((len(gains) / total_trades) * 100, 1) if total_trades > 0 else 0.0

    total_gains  = sum(gains)
    total_losses = sum(losses)
    profit_factor = round(total_gains / total_losses, 2) if total_losses > 0 else 0.0

    return (win_rate, profit_factor)