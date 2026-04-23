"""
strategies/systems/system6_momentum_short2.py

System 6 — Momentum Short #2 [REDESIGNED]
Signal : SQQQ

Entry conditions (configurable via config.py):
  1. NDX between MA250 min/max (SYSTEM6_MA250_MIN to SYSTEM6_MA250_MAX)
  2. NDX between MA20 min/max (SYSTEM6_MA20_MIN to SYSTEM6_MA20_MAX)
  3. Yesterday's ROC5 < threshold (SYSTEM6_ROC5_YESTERDAY_MAX)
  4. Today's ROC5 is MORE negative than yesterday (accelerating down)
  5. ROC 20-day < threshold (SYSTEM6_ROC20_MAX)

Each condition can be toggled on/off via SYSTEM6_CHECK_* flags in config.py
"""

import config
from risk.position_sizer import SystemResult


class System6MomentumShort2:

    SIGNAL    = "SQQQ"
    SYSTEM_ID = 6

    def evaluate(self, signals: dict) -> SystemResult:
        if not config.SYSTEM6_ENABLED:
            return SystemResult(
                system_id=self.SYSTEM_ID,
                signal=self.SIGNAL,
                raw_size=0.0,
                fired=False,
                reason="System 6 disabled in config"
            )

        ndx_vs_ma250 = signals["ndx_vs_ma250_pct"]
        ndx_vs_ma20  = signals["ndx_vs_ma20_pct"]
        roc_5d       = signals["roc_5d"]
        roc_5d_prev  = signals["roc_5d_prev"]
        roc_20d      = signals["roc_20d"]

        # ── Check each condition (only if enabled in config) ────────
        conditions = {}
        
        if config.SYSTEM6_CHECK_MA250:
            c1 = config.SYSTEM6_MA250_MIN <= ndx_vs_ma250 <= config.SYSTEM6_MA250_MAX
            conditions[f"MA250 between {config.SYSTEM6_MA250_MIN}% and {config.SYSTEM6_MA250_MAX}%"] = c1
        
        if config.SYSTEM6_CHECK_MA20:
            c2 = config.SYSTEM6_MA20_MIN <= ndx_vs_ma20 <= config.SYSTEM6_MA20_MAX
            conditions[f"MA20 between {config.SYSTEM6_MA20_MIN}% and {config.SYSTEM6_MA20_MAX}%"] = c2
        
        if config.SYSTEM6_CHECK_ROC5_WORSENING:
            yesterday_weak = roc_5d_prev < config.SYSTEM6_ROC5_YESTERDAY_MAX
            today_worse = roc_5d < roc_5d_prev  # Today more negative than yesterday
            c3 = yesterday_weak and today_worse
            conditions[f"ROC5 yesterday < {config.SYSTEM6_ROC5_YESTERDAY_MAX}% AND today worse"] = c3
        
        if config.SYSTEM6_CHECK_ROC20:
            c4 = roc_20d < config.SYSTEM6_ROC20_MAX
            conditions[f"ROC 20d < {config.SYSTEM6_ROC20_MAX}%"] = c4

        fired = len(conditions) > 0 and all(conditions.values())

        roc5_worsening = roc_5d < roc_5d_prev if config.SYSTEM6_CHECK_ROC5_WORSENING else False
        self._log(signals, conditions, fired, roc5_worsening)
        reason = self._reason(conditions, fired, signals, roc5_worsening)
        
        return SystemResult(
            system_id=self.SYSTEM_ID,
            signal=self.SIGNAL,
            raw_size=0.0,
            fired=fired,
            reason=reason,
        )

    def _reason(self, conditions: dict, fired: bool, signals: dict, worsening: bool) -> str:
        if fired:
            return (f"Accelerating short — MA250 {signals['ndx_vs_ma250_pct']:+.1f}%, "
                    f"MA20 {signals['ndx_vs_ma20_pct']:+.1f}%, "
                    f"ROC5 {signals['roc_5d_prev']:+.1f}% → {signals['roc_5d']:+.1f}% (worsening), "
                    f"ROC20 {signals['roc_20d']:+.1f}%")
        if not conditions:
            return "All conditions disabled in config"
        failed = [k for k, v in conditions.items() if not v]
        if config.SYSTEM6_CHECK_ROC5_WORSENING and not worsening:
            failed.append(f"ROC5 not worsening (prev={signals['roc_5d_prev']:+.2f}% today={signals['roc_5d']:+.2f}%)")
        return f"Failed: {', '.join(failed)}"

    def _log(self, signals: dict, conditions: dict, fired: bool, worsening: bool):
        status = "FIRED" if fired else "silent"
        print(f"\n[System 6 — Momentum Short #2] {status}")
        
        if not conditions:
            print(f"  ⚠️  All conditions disabled in config")
            return
        
        if config.SYSTEM6_CHECK_MA250:
            c = conditions.get(f"MA250 between {config.SYSTEM6_MA250_MIN}% and {config.SYSTEM6_MA250_MAX}%", False)
            print(f"  NDX vs MA250 : {signals['ndx_vs_ma250_pct']:+.2f}%   need {config.SYSTEM6_MA250_MIN}% to {config.SYSTEM6_MA250_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM6_CHECK_MA20:
            c = conditions.get(f"MA20 between {config.SYSTEM6_MA20_MIN}% and {config.SYSTEM6_MA20_MAX}%", False)
            print(f"  NDX vs MA20  : {signals['ndx_vs_ma20_pct']:+.2f}%   need {config.SYSTEM6_MA20_MIN}% to {config.SYSTEM6_MA20_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM6_CHECK_ROC5_WORSENING:
            c = conditions.get(f"ROC5 yesterday < {config.SYSTEM6_ROC5_YESTERDAY_MAX}% AND today worse", False)
            print(f"  ROC 5d prev  : {signals['roc_5d_prev']:+.2f}%   need < {config.SYSTEM6_ROC5_YESTERDAY_MAX}%  {'✓' if signals['roc_5d_prev'] < config.SYSTEM6_ROC5_YESTERDAY_MAX else '✗'}")
            print(f"  ROC 5d worse : prev={signals['roc_5d_prev']:+.2f}% → today={signals['roc_5d']:+.2f}%  {'✓' if worsening else '✗'}")
        
        if config.SYSTEM6_CHECK_ROC20:
            c = conditions.get(f"ROC 20d < {config.SYSTEM6_ROC20_MAX}%", False)
            print(f"  ROC 20d      : {signals['roc_20d']:+.2f}%   need < {config.SYSTEM6_ROC20_MAX}%  {'✓' if c else '✗'}")
