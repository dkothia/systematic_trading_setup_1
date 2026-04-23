from .base_strategy import BaseStrategy


class VIXRegimeStrategy(BaseStrategy):
    """
    VIX Volatility Regime Strategy.

    The VIX (CBOE Volatility Index) measures how fearful the market is.
    Low VIX = calm, trending market → good for TQQQ
    High VIX = panic, crashing market → good for SQQQ
    Mid VIX  = uncertain → stay in CASH

    Default thresholds (can be customized in __init__):
      VIX < 20  → TQQQ  (calm, institutions are buying)
      VIX > 30  → SQQQ  (fear spike, market likely crashing)
      VIX 20-30 → CASH  (uncertainty zone, too risky either way)

    Why this works:
      VIX spikes fast during crashes (COVID, 2022 selloff).
      SQQQ explodes during these spikes. Once VIX calms down,
      TQQQ benefits from the recovery.

    Best conditions: clear crash or clear calm periods
    Worst conditions: sustained mid-level anxiety (VIX stuck at 22-28)
    """

    def __init__(self, vix_low: float = 20.0, vix_high: float = 30.0):
        """
        Args:
            vix_low:  VIX below this → TQQQ signal (default 20)
            vix_high: VIX above this → SQQQ signal (default 30)
            Between vix_low and vix_high → CASH
        """
        self.vix_low  = vix_low
        self.vix_high = vix_high

    def get_name(self) -> str:
        return f"VIX Regime (Low={self.vix_low} High={self.vix_high})"

    def generate_signal(self, data: dict) -> str:
        """
        Returns TQQQ, SQQQ, or CASH based on current VIX level.
        """
        vix = data["vix"]

        if vix < self.vix_low:
            signal = "TQQQ"
        elif vix > self.vix_high:
            signal = "SQQQ"
        else:
            signal = "CASH"

        self._log(data, signal)
        return signal

    def get_confidence(self, data: dict) -> float:
        """
        Confidence = how far VIX is from its thresholds.

        Very low VIX (e.g. 12) → very confident TQQQ (0.9+)
        VIX right at threshold  → low confidence (0.5)
        Very high VIX (e.g. 40) → very confident SQQQ (0.9+)
        """
        vix = data["vix"]

        if vix < self.vix_low:
            # How far below vix_low? More room = more confident
            distance = self.vix_low - vix
            confidence = 0.5 + min(distance / self.vix_low, 0.45)

        elif vix > self.vix_high:
            # How far above vix_high? Higher VIX = more confident in crash
            distance = vix - self.vix_high
            confidence = 0.5 + min(distance / self.vix_high, 0.45)

        else:
            # In the neutral zone — low confidence regardless
            # Closer to vix_low → slightly bullish lean
            mid = (self.vix_low + self.vix_high) / 2
            confidence = 0.3 + abs(vix - mid) / (self.vix_high - self.vix_low) * 0.1

        return round(confidence, 2)

    def get_regime_label(self, vix: float) -> str:
        """Human-readable label for current VIX regime."""
        if vix < 15:
            return "COMPLACENT (very low fear)"
        elif vix < self.vix_low:
            return "CALM (low fear)"
        elif vix < self.vix_high:
            return "UNCERTAIN (elevated fear)"
        elif vix < 40:
            return "FEARFUL (high fear)"
        else:
            return "PANIC (extreme fear)"

    def _log(self, data: dict, signal: str):
        vix   = data["vix"]
        label = self.get_regime_label(vix)
        print(f"[VIXRegime] VIX: {vix:.1f} → Regime: {label} → Signal: {signal} "
              f"(confidence: {self.get_confidence(data):.2f})")