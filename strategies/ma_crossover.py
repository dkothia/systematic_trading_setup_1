from .base_strategy import BaseStrategy


class MACrossoverStrategy(BaseStrategy):
    """
    Moving Average Crossover Strategy.

    Logic:
      - QQQ price above 200-day MA → TQQQ (bull market, go long)
      - QQQ price below 200-day MA → SQQQ (bear market, go short)

    Optional tighter filter using 50-day MA:
      - Price above BOTH 50MA and 200MA → strong TQQQ signal
      - Price below BOTH 50MA and 200MA → strong SQQQ signal
      - Price between 50MA and 200MA    → CASH (conflicting, stay out)

    Why this works:
      The 200-day MA is the most widely watched trend indicator.
      When QQQ is above it, institutions are buying. Below it, they're selling.
      TQQQ/SQQQ amplify that trend 3x.

    Best conditions: trending markets (2020 recovery, 2022 crash)
    Worst conditions: choppy sideways markets (lots of false signals)
    """

    def __init__(self, use_50ma_filter: bool = False):
        """
        Args:
            use_50ma_filter: if True, requires BOTH MAs to agree before trading.
                             More conservative — fewer trades, misses some moves,
                             but avoids false signals near the 200MA.
        """
        self.use_50ma_filter = use_50ma_filter

    def get_name(self) -> str:
        if self.use_50ma_filter:
            return "MA Crossover (50 + 200 Filter)"
        return "MA Crossover (200-day)"

    def generate_signal(self, data: dict) -> str:
        """
        Returns TQQQ, SQQQ, or CASH based on QQQ vs its moving averages.
        """
        above_ma200 = data["above_ma200"]
        above_ma50  = data["above_ma50"]

        if self.use_50ma_filter:
            # Both MAs must agree
            if above_ma200 and above_ma50:
                signal = "TQQQ"
            elif not above_ma200 and not above_ma50:
                signal = "SQQQ"
            else:
                signal = "CASH"   # MAs disagree — stay out
        else:
            # Simple: just use 200MA
            signal = "TQQQ" if above_ma200 else "SQQQ"

        self._log(data, signal)
        return signal

    def get_confidence(self, data: dict) -> float:
        """
        Confidence = how far QQQ is from the 200MA (as a %).
        The further away, the stronger the trend, the more confident.

        Examples:
          QQQ is 10% above 200MA → confidence = 0.85
          QQQ is 1% above 200MA  → confidence = 0.55 (just crossed, weak)
          QQQ is 5% below 200MA  → confidence = 0.75 (bearish)
        """
        qqq_price = data["qqq_price"]
        ma200     = data["qqq_ma200"]

        distance_pct = abs((qqq_price - ma200) / ma200)  # e.g. 0.05 = 5% away

        # Scale: 0% away = 0.5 confidence, 10%+ away = 0.95 confidence
        confidence = 0.5 + min(distance_pct * 4.5, 0.45)
        return round(confidence, 2)

    def _log(self, data: dict, signal: str):
        direction = "ABOVE" if data["above_ma200"] else "BELOW"
        print(f"[MACrossover] QQQ ${data['qqq_price']:.2f} is {direction} 200MA "
              f"(${data['qqq_ma200']:.2f}) → Signal: {signal} "
              f"(confidence: {self.get_confidence(data):.2f})")