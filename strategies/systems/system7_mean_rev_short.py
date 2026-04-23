"""
strategies/systems/system7_mean_rev_short.py

System 7 — Fade Extremes Short [COMPLETELY REDESIGNED]
Signal : SQQQ (15% position cap)

Entry conditions (configurable via config.py):
  1. NDX between MA250 min/max (overbought zone: SYSTEM7_MA250_MIN to SYSTEM7_MA250_MAX)
  2. NDX between MA20 min/max (extended: SYSTEM7_MA20_MIN to SYSTEM7_MA20_MAX)
  3. ROC 5-day < threshold (DECELERATING - SYSTEM7_ROC5_MAX)
  4. ROC 20-day in range (rally confirmed but 5d losing steam)

Each condition can be toggled on/off via SYSTEM7_CHECK_* flags in config.py
"""

import config
from risk.position_sizer import SystemResult


class System7MeanRevShort:

    SIGNAL    = "SQQQ"
    SYSTEM_ID = 7

    def evaluate(self, signals: dict) -> SystemResult:
        if not config.SYSTEM7_ENABLED:
            return SystemResult(
                system_id=self.SYSTEM_ID,
                signal=self.SIGNAL,
                raw_size=0.0,
                fired=False,
                reason="System 7 disabled in config"
            )

        ndx_vs_ma250 = signals["ndx_vs_ma250_pct"]
        ndx_vs_ma20  = signals["ndx_vs_ma20_pct"]
        roc_5d       = signals["roc_5d"]
        roc_20d      = signals["roc_20d"]
        ma20         = signals.get("ma20", 0)
        ma250        = signals.get("ma250", 0)

        # ── Check each condition (only if enabled in config) ────────
        conditions = {}
        
        # CRITICAL: Bull regime check (MA20 > MA250)
        if config.SYSTEM7_CHECK_BULL_REGIME and config.SYSTEM7_REQUIRE_MA20_ABOVE_MA250:
            bull_regime = ma20 > ma250
            conditions[f"Bull Regime (MA20 > MA250)"] = bull_regime
            if not bull_regime:
                # Early exit if not in bull regime
                return SystemResult(
                    system_id=self.SYSTEM_ID,
                    signal=self.SIGNAL,
                    raw_size=0.0,
                    fired=False,
                    reason=f"❌ Bear regime: MA20 ({ma20:.0f}) < MA250 ({ma250:.0f}) - cannot fade"
                )
        
        if config.SYSTEM7_CHECK_MA250:
            c1 = config.SYSTEM7_MA250_MIN <= ndx_vs_ma250 <= config.SYSTEM7_MA250_MAX
            conditions[f"MA250 between +{config.SYSTEM7_MA250_MIN}% and +{config.SYSTEM7_MA250_MAX}%"] = c1
        
        if config.SYSTEM7_CHECK_MA20:
            c2 = config.SYSTEM7_MA20_MIN <= ndx_vs_ma20 <= config.SYSTEM7_MA20_MAX
            conditions[f"MA20 between +{config.SYSTEM7_MA20_MIN}% and +{config.SYSTEM7_MA20_MAX}%"] = c2
        
        if config.SYSTEM7_CHECK_ROC5_DECEL:
            # KEY: ROC5 is LOSING steam (< threshold, not extreme positive)
            c3 = roc_5d < config.SYSTEM7_ROC5_MAX
            conditions[f"ROC 5d < +{config.SYSTEM7_ROC5_MAX}% (decelerating)"] = c3
        
        if config.SYSTEM7_CHECK_ROC20:
            # ROC20 in range: positive (rally happened) but not extreme
            c4 = config.SYSTEM7_ROC20_MIN <= roc_20d <= config.SYSTEM7_ROC20_MAX
            conditions[f"ROC 20d between +{config.SYSTEM7_ROC20_MIN}% and +{config.SYSTEM7_ROC20_MAX}%"] = c4

        fired = len(conditions) > 0 and all(conditions.values())

        self._log(signals, conditions, fired)
        reason = self._reason(conditions, fired, signals)
        
        return SystemResult(
            system_id=self.SYSTEM_ID,
            signal=self.SIGNAL,
            raw_size=0.0,
            fired=fired,
            reason=reason,
        )

    def _reason(self, conditions: dict, fired: bool, signals: dict) -> str:
        if fired:
            return (f"Fade extremes short — Overbought but losing steam: "
                    f"MA250 {signals['ndx_vs_ma250_pct']:+.1f}%, "
                    f"MA20 {signals['ndx_vs_ma20_pct']:+.1f}%, "
                    f"ROC5 {signals['roc_5d']:+.1f}% (decel), "
                    f"ROC20 {signals['roc_20d']:+.1f}%")
        if not conditions:
            return "All conditions disabled in config"
        failed = [k for k, v in conditions.items() if not v]
        return f"Failed: {', '.join(failed)}"

    def _log(self, signals: dict, conditions: dict, fired: bool):
        status = "FIRED (15% cap)" if fired else "silent"
        print(f"\n[System 7 — Fade Extremes Short] {status}")
        
        if not conditions:
            print(f"  ⚠️  All conditions disabled in config")
            return
        
        if config.SYSTEM7_CHECK_MA250:
            c = conditions.get(f"MA250 between +{config.SYSTEM7_MA250_MIN}% and +{config.SYSTEM7_MA250_MAX}%", False)
            print(f"  NDX vs MA250 : {signals['ndx_vs_ma250_pct']:+.2f}%   need +{config.SYSTEM7_MA250_MIN}% to +{config.SYSTEM7_MA250_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM7_CHECK_MA20:
            c = conditions.get(f"MA20 between +{config.SYSTEM7_MA20_MIN}% and +{config.SYSTEM7_MA20_MAX}%", False)
            print(f"  NDX vs MA20  : {signals['ndx_vs_ma20_pct']:+.2f}%   need +{config.SYSTEM7_MA20_MIN}% to +{config.SYSTEM7_MA20_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM7_CHECK_ROC5_DECEL:
            c = conditions.get(f"ROC 5d < +{config.SYSTEM7_ROC5_MAX}% (decelerating)", False)
            print(f"  ROC 5d decel : {signals['roc_5d']:+.2f}%   need < +{config.SYSTEM7_ROC5_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM7_CHECK_ROC20:
            c = conditions.get(f"ROC 20d between +{config.SYSTEM7_ROC20_MIN}% and +{config.SYSTEM7_ROC20_MAX}%", False)
            print(f"  ROC 20d      : {signals['roc_20d']:+.2f}%   need +{config.SYSTEM7_ROC20_MIN}% to +{config.SYSTEM7_ROC20_MAX}%  {'✓' if c else '✗'}")
