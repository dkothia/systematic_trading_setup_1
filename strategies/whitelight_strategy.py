"""
strategies/whitelight_strategy.py

Whitelight Strategy — Orchestrator
Runs all 7 systems, collects results, passes to position sizer.
Returns one final trade decision.

This file contains NO market data logic and NO per-system rules.
It only wires things together.

Usage:
    from strategies.whitelight_strategy import WhitelightStrategy

    strategy = WhitelightStrategy()
    result   = strategy.run(portfolio_value=10000, vix=18.5)

    # result dict:
    # {
    #   "signal":        "TQQQ" | "SQQQ" | "CASH"
    #   "net_pct":       0.65      <- 65% of portfolio
    #   "dollar_amount": 6500.0
    #   "tqqq_score":    0.90
    #   "sqqq_score":    0.25
    #   "vix_scalar":    0.90
    #   "fired_systems": [1, 2]
    #   "blocked":       False
    #   "cash_pct":      0.35
    # }
"""

from strategies.signals import NDXSignals
from strategies.systems import (
    System1MomentumLong,
    System2MeanRevLong1,
    System3MeanRevLong2,
    System4MeanRevLong3,
    System5MomentumShort1,
    System6MomentumShort2,
    System7MeanRevShort,
)
from risk.position_sizer import WhitelightPositionSizer


class WhitelightStrategy:
    """
    Orchestrates all 7 systems and produces a single trade decision.

    Instantiate once and call run() each trading day at 3:50pm ET.
    The NDXSignals object caches data within the session.
    """

    def __init__(self, circuit_breaker_pct: float = 0.20, disable_circuit_breaker: bool = False):
        # Data layer
        self.signals_fetcher = NDXSignals()

        # 7 systems — instantiated once, stateless evaluate() called each day
        self.systems = [
            System1MomentumLong(),
            System2MeanRevLong1(),
            System3MeanRevLong2(),
            System4MeanRevLong3(),
            System5MomentumShort1(),
            System6MomentumShort2(),
            System7MeanRevShort(),
        ]

        # Position sizer — holds circuit breaker state across days
        self.sizer = WhitelightPositionSizer(
            circuit_breaker_pct=circuit_breaker_pct,
            disable_circuit_breaker=disable_circuit_breaker
        )

    # ─────────────────────────────────────────
    # MAIN METHOD
    # ─────────────────────────────────────────

    def run(
        self,
        portfolio_value:  float,
        vix:              float,
        force_refresh:    bool = False,
        signals:          dict = None,  # Allow pre-calculated signals (for backtesting)
        date:             str = None,   # Date being evaluated (for backtesting)
        current_position: str = "CASH", # Current position (TQQQ/SQQQ/CASH)
        evaluation_number: int = None,  # Evaluation counter (for backtesting)
    ) -> dict:
        """
        Run the full Whitelight strategy for today.
        Call this once at 3:50pm ET every trading day.

        Args:
            portfolio_value: current total portfolio value ($)
            vix:             current VIX level
            force_refresh:   re-fetch market data even if cached
            signals:         pre-calculated signals dict (for backtesting - bypasses live fetch)
            date:            date being evaluated (for display)
            current_position: current position (TQQQ/SQQQ/CASH)
            evaluation_number: evaluation counter for tracking

        Returns:
            dict with signal, net_pct, dollar_amount, fired_systems, etc.
        """
        date_str = str(date) if date else "LIVE"
        eval_str = f"#{evaluation_number}" if evaluation_number else ""
        
        print(f"\n[Whitelight] ══════════════════════════════════════════")
        print(f"[Whitelight] {eval_str} Date: {date_str}")
        print(f"[Whitelight] Portfolio: ${portfolio_value:,.2f}  |  VIX: {vix:.1f}  |  Position: {current_position}")
        print(f"[Whitelight] ══════════════════════════════════════════")

        # ── Step 1: Fetch market data (or use provided signals) ──────────
        if signals is None:
            signals = self.signals_fetcher.get(force_refresh=force_refresh)

        # ── Step 2: Run all 7 systems ────────────────────────────────────
        results = []
        for system in self.systems:
            result = system.evaluate(signals)
            results.append(result)

        # ── Step 3: Print summary of which systems fired ─────────────────
        self._print_summary(results)

        # ── Step 4: Calculate net position ──────────────────────────────
        decision = self.sizer.calculate_net_position(
            system_results  = results,
            portfolio_value = portfolio_value,
            vix             = vix,
            dist_ma250_pct  = signals["dist_ma250_pct"],
            signals         = signals,  # Pass full signals for regime checks
        )

        # ── Step 5: Attach signals snapshot for logging ──────────────────
        decision["signals"] = signals

        # Determine if a trade will be executed
        trade_action = "NO TRADE (holding)" if decision['signal'] == current_position else f"TRADE: {current_position} → {decision['signal']}"
        
        print(f"\n[Whitelight] FINAL DECISION: {decision['signal']} "
              f"{decision['net_pct']:.1%} "
              f"(${decision['dollar_amount']:,.2f})  "
              f"Cash: {decision['cash_pct']:.1%}")
        print(f"[Whitelight] ACTION: {trade_action}")
        print("[Whitelight] ══════════════════════════════════════════\n")

        return decision

    def check_circuit_breaker(self, portfolio_value: float) -> bool:
        """
        Check if the circuit breaker is active.
        Call this before run() as an early-exit safety check.

        Returns True if trading is halted.
        """
        return self.sizer.check_circuit_breaker(portfolio_value)

    def reset_circuit_breaker(self):
        """Manually reset the circuit breaker after reviewing the drawdown."""
        self.sizer.reset_circuit_breaker()

    def get_status(self, portfolio_value: float) -> dict:
        """Returns current risk state — useful for dashboards and alerts."""
        return self.sizer.get_status(portfolio_value)

    def get_name(self):
        return "WhitelightStrategy"

    def generate_signal(self, signal_data: dict) -> str:
        """
        Adapter for backtesting: returns the trade signal only.
        Uses the portfolio_value from signal_data if provided, else defaults to $10,000.
        """
        portfolio_value = signal_data.get("portfolio_value", 10000.0)
        date = signal_data.get("date", None)
        current_position = signal_data.get("current_position", "CASH")
        evaluation_number = signal_data.get("evaluation_number", None)
        
        result = self.run(
            portfolio_value=portfolio_value,
            vix=signal_data.get("vix", 20.0),
            force_refresh=False,
            signals=signal_data,  # Pass historical signals to avoid live fetch
            date=str(date) if date else None,
            current_position=current_position,
            evaluation_number=evaluation_number
        )
        # Store fired systems and full decision for backtesting tracking
        self._last_fired_systems = result.get("fired_systems", [])
        self._last_decision = result  # Store full decision including position %
        return result["signal"]
    
    def get_last_decision(self) -> dict:
        """Returns the full decision dict from the last evaluation (for backtesting)."""
        return getattr(self, '_last_decision', {})
    
    def get_last_fired_systems(self) -> list:
        """Returns the list of system IDs that fired in the last evaluation."""
        return getattr(self, '_last_fired_systems', [])

    def get_confidence(self, signal_data: dict) -> float:
        """
        Adapter for backtesting: returns the net_pct as a confidence proxy.
        """
        portfolio_value = signal_data.get("portfolio_value", 10000.0)
        result = self.run(
            portfolio_value=portfolio_value,
            vix=signal_data.get("vix", 20.0),
            force_refresh=False,
            signals=signal_data  # Pass historical signals
        )
        return result["net_pct"]
    
    def _debug_get_system_conditions(self, signal_data: dict) -> dict:
        """
        Debug method for backtesting: returns how many conditions each system met.
        Used by near-miss diagnostic.
        """
        # Get signals
        signals = self.signals_fetcher.get(force_refresh=False)
        
        # Manually check System 1 conditions (4 total - BB removed, RELAXED thresholds)
        c1 = signals["ndx_vs_ma250_pct"] > 0.0
        c2 = -3.0 <= signals["ndx_vs_ma20_pct"] <= 10.0  # Relaxed to allow small dips
        c3 = signals["roc_5d"] > -2.0  # Relaxed
        c4 = signals["roc_20d"] > -5.0  # Relaxed
        sys1_conditions_met = sum([c1, c2, c3, c4])
        
        # Manually check System 2 conditions (4 total - BB removed, RELAXED thresholds)
        c1 = True  # MA250 anywhere
        c2 = -10.0 <= signals["ndx_vs_ma20_pct"] <= -0.5  # Relaxed
        c3 = signals["roc_5d"] < -0.5  # Relaxed
        c4 = signals["roc_20d"] < -1.0  # Relaxed
        sys2_conditions_met = sum([c1, c2, c3, c4])
        
        return {
            1: sys1_conditions_met,
            2: sys2_conditions_met
        }

    # ─────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────

    def _print_summary(self, results: list):
        """Print a clean table of which systems fired."""
        print("\n[Whitelight] ── System Results ──────────────────────")
        for r in results:
            status = f"{'FIRED':8} → {r.signal}" if r.fired else f"{'silent':8}"
            print(f"[Whitelight]   System {r.system_id}: {status}  {r.reason[:70]}")
        fired_ids = [r.system_id for r in results if r.fired]
        print(f"[Whitelight] Fired: {fired_ids if fired_ids else 'NONE'}")
        print("[Whitelight] ─────────────────────────────────────────")
