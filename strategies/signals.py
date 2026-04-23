"""
strategies/signals.py

Fetches all NDX market data needed by the 7 Whitelight systems
and packages it into one clea        # ── Moving Averages ─────────────────────────────────────────────
        ma20  = close.rolling(self.MA20_PERIOD).mean()
        ma50  = close.rolling(50).mean()
        ma100 = close.rolling(100).mean()
        ma250 = close.rolling(self.MA250_PERIOD).mean()

        # ── Bollinger Bands ──────────────────────────────────────────────t.

All 7 systems read from this dict — they never fetch their own data.
This means one API call per day, not seven.

Output dict structure:
    {
        "ndx_price":        float,   # today's NDX closing price
        "ma20":             float,   # 20-day moving average
        "ma250":            float,   # 250-day moving average
        "ndx_vs_ma20_pct":  float,   # % above/below MA20  (+5.2 = 5.2% above, -3.1 = 3.1% below)
        "ndx_vs_ma250_pct": float,   # % above/below MA250
        "bb_upper":         float,   # upper Bollinger Band value
        "bb_lower":         float,   # lower Bollinger Band value
        "bb_vs_upper_pct":  float,   # % NDX is above/below upper BB (+1.5 = 1.5% above)
        "bb_vs_lower_pct":  float,   # % NDX is above/below lower BB (-2.1 = 2.1% below)
        "bb_days_above_upper": int,  # consecutive days price has been at/above upper BB
        "bb_days_below_lower": int,  # consecutive days price has been at/below lower BB
        "bb_crossed_inside_lower": bool,  # True if price was below lower BB yesterday, above today
        "roc_5d":           float,   # 5-day rate of change % (+3.2 or -4.1)
        "roc_20d":          float,   # 20-day rate of change %
        "roc_5d_prev":      float,   # yesterday's ROC 5d (used to detect worsening)
        "dist_ma250_pct":   float,   # absolute distance from MA250 (always positive, for sizing)
        "timestamp":        str,     # date of this data
    }
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime
import config


class NDXSignals:
    """
    Fetches and calculates all indicators needed by the 7 Whitelight systems.

    Uses ^NDX (Nasdaq-100 index) not QQQ — this is the raw index
    that Whitelight and Adaptive Investments were both built on.

    All parameters are pulled from config.py for centralized tuning.
    """

    def __init__(self):
        self._cache = None          # cache so we don't re-fetch mid-session
        self._cache_date = None
        
        # Pull all parameters from config
        self.BB_PERIOD = config.BB_PERIOD
        self.BB_STD = config.BB_STD_DEV
        self.MA20_PERIOD = config.MA20_PERIOD
        self.MA250_PERIOD = config.MA250_PERIOD
        self.BB_RIDING_DAYS = config.BB_RIDING_DAYS

    # ─────────────────────────────────────────
    # MAIN METHOD
    # ─────────────────────────────────────────

    def get(self, force_refresh: bool = False) -> dict:
        """
        Returns today's full signal dict.
        Cached after first call — safe to call multiple times.

        Args:
            force_refresh: if True, re-fetches even if cached
        """
        today = datetime.now().date()

        if self._cache and self._cache_date == today and not force_refresh:
            return self._cache

        df = self._fetch_raw()
        signals = self._calculate(df)

        self._cache      = signals
        self._cache_date = today

        self._print(signals)
        return signals

    # ─────────────────────────────────────────
    # FETCH
    # ─────────────────────────────────────────

    def _fetch_raw(self) -> pd.DataFrame:
        """
        Download NDX history.
        Need at least 250 days for MA250, plus buffer for ROC calculations.
        Uses period from config.py
        """
        print("[Signals] Fetching NDX data...")
        df = yf.download("^NDX", period=config.NDX_DATA_PERIOD, interval="1d", progress=False)

        if df.empty:
            raise ValueError("[Signals] No data returned from yfinance for ^NDX")

        # Flatten multi-index columns if present
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        df = df[["Close"]].copy()
        df.dropna(inplace=True)
        print(f"[Signals] Downloaded {len(df)} days of NDX data.")
        return df

    # ─────────────────────────────────────────
    # CALCULATE
    # ─────────────────────────────────────────

    def _calculate(self, df: pd.DataFrame) -> dict:
        """Run all indicator calculations on the raw price series."""

        close = df["Close"]

        # ── Moving Averages ──────────────────────────────────────────────
        ma20  = close.rolling(self.MA20_PERIOD).mean()
        ma50  = close.rolling(50).mean()
        ma100 = close.rolling(100).mean()
        ma250 = close.rolling(self.MA250_PERIOD).mean()

        # ── Bollinger Bands ──────────────────────────────────────────────
        bb_std    = close.rolling(self.BB_PERIOD).std()
        bb_upper  = ma20 + (self.BB_STD * bb_std)
        bb_lower  = ma20 - (self.BB_STD * bb_std)

        # ── Rate of Change ───────────────────────────────────────────────
        roc_5d  = close.pct_change(5)  * 100   # % change over 5 days
        roc_20d = close.pct_change(20) * 100   # % change over 20 days

        # ── Latest values (today = last row) ────────────────────────────
        today_price  = float(close.iloc[-1])
        today_ma20   = float(ma20.iloc[-1])
        today_ma50   = float(ma50.iloc[-1])
        today_ma100  = float(ma100.iloc[-1])
        today_ma250  = float(ma250.iloc[-1])
        today_bbu    = float(bb_upper.iloc[-1])
        today_bbl    = float(bb_lower.iloc[-1])
        today_roc5   = float(roc_5d.iloc[-1])
        today_roc20  = float(roc_20d.iloc[-1])

        # Yesterday's ROC 5d (to detect worsening)
        prev_roc5    = float(roc_5d.iloc[-2]) if len(roc_5d) > 1 else today_roc5
        
        # ── MA Slopes (10-day change in MA value as %) ──────────────────
        # Positive slope = MA trending up, negative = trending down
        ma50_slope  = 0.0
        ma100_slope = 0.0
        ma250_slope = 0.0
        
        if len(ma50) > 10:
            ma50_10_days_ago = float(ma50.iloc[-11])
            ma50_slope = ((today_ma50 - ma50_10_days_ago) / ma50_10_days_ago) * 100
        
        if len(ma100) > 10:
            ma100_10_days_ago = float(ma100.iloc[-11])
            ma100_slope = ((today_ma100 - ma100_10_days_ago) / ma100_10_days_ago) * 100
        
        if len(ma250) > 10:
            ma250_10_days_ago = float(ma250.iloc[-11])
            ma250_slope = ((today_ma250 - ma250_10_days_ago) / ma250_10_days_ago) * 100

        # ── % distance calculations (signed) ────────────────────────────
        ndx_vs_ma20_pct  = ((today_price - today_ma20)  / today_ma20)  * 100
        ndx_vs_ma250_pct = ((today_price - today_ma250) / today_ma250) * 100

        # % NDX is vs Bollinger Bands
        # positive = above the band, negative = below the band
        bb_vs_upper_pct  = ((today_price - today_bbu) / today_bbu) * 100
        bb_vs_lower_pct  = ((today_price - today_bbl) / today_bbl) * 100

        # Absolute distance from MA250 (always positive — used for position sizing)
        dist_ma250_pct   = abs(ndx_vs_ma250_pct)

        # ── Days Above MA250 (for persistence boost) ────────────────────
        # Count consecutive days price has been above MA250
        # Used to reward sustained trends in position sizing
        days_above_ma250 = self._count_consecutive_days(
            close, ma250, direction="above"
        )

        # ── Consecutive BB band days ─────────────────────────────────────
        bb_days_above_upper = self._count_consecutive_days(
            close, bb_upper, direction="above"
        )
        bb_days_below_lower = self._count_consecutive_days(
            close, bb_lower, direction="below"
        )

        # ── BB crossed back inside lower band ───────────────────────────
        # True if: yesterday price was BELOW lower BB, today price is ABOVE lower BB
        yesterday_price = float(close.iloc[-2]) if len(close) > 1 else today_price
        yesterday_bbl   = float(bb_lower.iloc[-2]) if len(bb_lower) > 1 else today_bbl

        bb_crossed_inside_lower = (
            yesterday_price < yesterday_bbl and   # was below lower BB
            today_price     > today_bbl            # now above lower BB
        )

        timestamp = str(close.index[-1].date())

        return {
            "ndx_price":               round(today_price,  2),
            "ma20":                    round(today_ma20,   2),
            "ma50":                    round(today_ma50,   2),
            "ma100":                   round(today_ma100,  2),
            "ma250":                   round(today_ma250,  2),
            "ma50_slope":              round(ma50_slope,   3),
            "ma100_slope":             round(ma100_slope,  3),
            "ma250_slope":             round(ma250_slope,  3),
            "ndx_vs_ma20_pct":         round(ndx_vs_ma20_pct,  3),
            "ndx_vs_ma250_pct":        round(ndx_vs_ma250_pct, 3),
            "bb_upper":                round(today_bbu,   2),
            "bb_lower":                round(today_bbl,   2),
            "bb_vs_upper_pct":         round(bb_vs_upper_pct,  3),
            "bb_vs_lower_pct":         round(bb_vs_lower_pct,  3),
            "bb_days_above_upper":     bb_days_above_upper,
            "bb_days_below_lower":     bb_days_below_lower,
            "bb_crossed_inside_lower": bb_crossed_inside_lower,
            "roc_5d":                  round(today_roc5,  3),
            "roc_20d":                 round(today_roc20, 3),
            "roc_5d_prev":             round(prev_roc5,   3),
            "dist_ma250_pct":          round(dist_ma250_pct, 3),
            "days_above_ma250":        days_above_ma250,
            "timestamp":               timestamp,
        }

    # ─────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────

    def _count_consecutive_days(
        self,
        price:     pd.Series,
        band:      pd.Series,
        direction: str        # "above" or "below"
    ) -> int:
        """
        Count how many consecutive days price has been
        above the upper band or below the lower band.

        Walks backwards from today until the streak breaks.
        """
        count = 0
        for i in range(len(price) - 1, -1, -1):
            p = float(price.iloc[i])
            b = float(band.iloc[i])
            if direction == "above" and p >= b:
                count += 1
            elif direction == "below" and p <= b:
                count += 1
            else:
                break
        return count

    def _print(self, s: dict):
        """Print a clean summary of today's signals."""
        print(f"\n[Signals] ══════════════════════════════════")
        print(f"[Signals] Date        : {s['timestamp']}")
        print(f"[Signals] NDX Price   : {s['ndx_price']:>10,.2f}")
        print(f"[Signals] MA20        : {s['ma20']:>10,.2f}  ({s['ndx_vs_ma20_pct']:+.2f}%)")
        print(f"[Signals] MA250       : {s['ma250']:>10,.2f}  ({s['ndx_vs_ma250_pct']:+.2f}%)")
        print(f"[Signals] BB Upper    : {s['bb_upper']:>10,.2f}  ({s['bb_vs_upper_pct']:+.2f}%)")
        print(f"[Signals] BB Lower    : {s['bb_lower']:>10,.2f}  ({s['bb_vs_lower_pct']:+.2f}%)")
        print(f"[Signals] BB days above upper : {s['bb_days_above_upper']}")
        print(f"[Signals] BB days below lower : {s['bb_days_below_lower']}")
        print(f"[Signals] BB crossed inside   : {s['bb_crossed_inside_lower']}")
        print(f"[Signals] ROC 5d      : {s['roc_5d']:>+10.3f}%  (prev: {s['roc_5d_prev']:+.3f}%)")
        print(f"[Signals] ROC 20d     : {s['roc_20d']:>+10.3f}%")
        print(f"[Signals] Dist MA250  : {s['dist_ma250_pct']:>10.3f}%")
        print(f"[Signals] ══════════════════════════════════\n")
