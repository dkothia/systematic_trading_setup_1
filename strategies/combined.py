from .base_strategy import BaseStrategy
from .ma_crossover import MACrossoverStrategy
from .vix_regime import VIXRegimeStrategy


class CombinedStrategy(BaseStrategy):
    """
    Multi-Strategy Aggregator.

    Runs multiple strategies simultaneously and combines their signals
    using confidence-weighted voting.

    How voting works:
      - Each strategy votes: TQQQ, SQQQ, or CASH
      - Each vote is weighted by that strategy's confidence score (0.0–1.0)
      - Votes are tallied: tqqq_score vs sqqq_score vs cash_score
      - Winning side wins — BUT only if it clears the agreement_threshold
      - If no side is dominant enough → CASH (when in doubt, stay out)

    Example vote:
      MACrossover  → TQQQ, confidence 0.80  (adds 0.80 to TQQQ score)
      VIXRegime    → TQQQ, confidence 0.70  (adds 0.70 to TQQQ score)
      Total:          TQQQ = 1.50, SQQQ = 0.00
      Decision:     → TQQQ ✅ (clear agreement)

    Example split:
      MACrossover  → TQQQ, confidence 0.60
      VIXRegime    → CASH, confidence 0.40
      Total:          TQQQ = 0.60, CASH = 0.40
      Decision:     → CASH (not enough agreement, stay out)
    """

    def __init__(
        self,
        strategies: list = None,
        agreement_threshold: float = 0.55
    ):
        """
        Args:
            strategies:          list of strategy objects to combine.
                                 Defaults to [MACrossover + VIXRegime].
            agreement_threshold: winning side must have at least this fraction
                                 of total score to act. Default 0.55 (55%).
                                 Higher = more conservative (fewer trades).
                                 Lower  = more aggressive (more trades).
        """
        if strategies is None:
            # Default: run both built-in strategies
            self.strategies = [
                MACrossoverStrategy(use_50ma_filter=False),
                VIXRegimeStrategy(vix_low=20.0, vix_high=30.0),
            ]
        else:
            self.strategies = strategies

        self.agreement_threshold = agreement_threshold

    def get_name(self) -> str:
        names = " + ".join(s.get_name() for s in self.strategies)
        return f"Combined ({names})"

    def generate_signal(self, data: dict) -> str:
        """
        Aggregates all strategy signals using confidence-weighted voting.
        Returns the winning signal, or CASH if no clear consensus.
        """
        scores   = {"TQQQ": 0.0, "SQQQ": 0.0, "CASH": 0.0}
        votes    = []

        # Collect each strategy's vote + confidence
        for strategy in self.strategies:
            signal     = strategy.generate_signal(data)
            confidence = strategy.get_confidence(data)
            scores[signal] += confidence

            votes.append({
                "strategy":   strategy.get_name(),
                "signal":     signal,
                "confidence": confidence
            })

        # Calculate total score and find winner
        total_score  = sum(scores.values())
        winning_side = max(scores, key=scores.get)
        winning_score = scores[winning_side]

        # Check if winner clears the agreement threshold
        if total_score > 0:
            agreement = winning_score / total_score
        else:
            agreement = 0.0

        if agreement >= self.agreement_threshold:
            final_signal = winning_side
        else:
            final_signal = "CASH"   # no clear consensus

        self._log(votes, scores, final_signal, agreement)
        return final_signal

    def get_confidence(self, data: dict) -> float:
        """
        Combined confidence = average confidence of all strategies
        that agree with the final signal.
        """
        signal = self.generate_signal(data)
        agreeing = [
            s.get_confidence(data)
            for s in self.strategies
            if s.generate_signal(data) == signal
        ]
        if not agreeing:
            return 0.3
        return round(sum(agreeing) / len(agreeing), 2)

    def add_strategy(self, strategy: BaseStrategy):
        """
        Dynamically add a new strategy to the combination.

        Usage:
            combined = CombinedStrategy()
            combined.add_strategy(RSIStrategy())
        """
        self.strategies.append(strategy)
        print(f"[Combined] Added strategy: {strategy.get_name()}")

    def remove_strategy(self, strategy_name: str):
        """Remove a strategy by name."""
        before = len(self.strategies)
        self.strategies = [s for s in self.strategies if s.get_name() != strategy_name]
        if len(self.strategies) < before:
            print(f"[Combined] Removed strategy: {strategy_name}")
        else:
            print(f"[Combined] Strategy not found: {strategy_name}")

    def get_all_signals(self, data: dict) -> list:
        """
        Returns each strategy's signal without combining.
        Useful for debugging or displaying in dashboards.

        Returns:
            [
              {"strategy": "MA Crossover", "signal": "TQQQ", "confidence": 0.8},
              {"strategy": "VIX Regime",   "signal": "TQQQ", "confidence": 0.7},
            ]
        """
        return [
            {
                "strategy":   s.get_name(),
                "signal":     s.generate_signal(data),
                "confidence": s.get_confidence(data)
            }
            for s in self.strategies
        ]

    def _log(self, votes: list, scores: dict, final_signal: str, agreement: float):
        print(f"\n[Combined] Votes:")
        for v in votes:
            bar = "█" * int(v["confidence"] * 10)
            print(f"  {v['strategy']:<35} → {v['signal']:4s}  "
                  f"confidence: {v['confidence']:.2f} {bar}")

        print(f"  Scores  → TQQQ: {scores['TQQQ']:.2f} | "
              f"SQQQ: {scores['SQQQ']:.2f} | "
              f"CASH: {scores['CASH']:.2f}")
        print(f"  Agreement: {agreement:.0%}  (threshold: {self.agreement_threshold:.0%})")
        print(f"  ▶ Final Signal: {final_signal}\n")