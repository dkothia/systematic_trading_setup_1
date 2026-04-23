"""
strategies/systems/system4_mean_rev_long3.py

System 4 — Mean Reversion Long #3 (Bounce Confirmation)
Signal : TQQQ

Entry conditions (configurable via config.py):
  1. NDX between MA250 min/max (SYSTEM4_MA250_MIN to SYSTEM4_MA250_MAX)
  2. NDX between MA20 min/max (SYSTEM4_MA20_MIN to SYSTEM4_MA20_MAX)
  3. ROC 5-day IMPROVING (yesterday < threshold, today better than yesterday)
  4. ROC 20-day RECOVERING (> SYSTEM4_ROC20_RECOVERY_MIN)

Each condition can be toggled on/off via SYSTEM4_CHECK_* flags in config.py
"""

import config
from risk.position_sizer import SystemResult


class System4MeanRevLong3:

    SIGNAL    = "TQQQ"
    SYSTEM_ID = 4

    def evaluate(self, signals: dict) -> SystemResult:
        if not config.SYSTEM4_ENABLED:
            return SystemResult(
                system_id=self.SYSTEM_ID,
                signal=self.SIGNAL,
                raw_size=0.0,
                fired=False,
                reason="System 4 disabled in config"
            )

        ndx_vs_ma250 = signals["ndx_vs_ma250_pct"]
        ndx_vs_ma20  = signals["ndx_vs_ma20_pct"]
        roc_5d       = signals["roc_5d"]
        roc_5d_prev  = signals["roc_5d_prev"]
        roc_20d      = signals["roc_20d"]

        # ── Check each condition (only if enabled in config) ────────
        conditions = {}
        
        if config.SYSTEM4_CHECK_MA250:
            c1 = config.SYSTEM4_MA250_MIN <= ndx_vs_ma250 <= config.SYSTEM4_MA250_MAX
            conditions[f"MA250 between {config.SYSTEM4_MA250_MIN}% and {config.SYSTEM4_MA250_MAX}%"] = c1
        
        if config.SYSTEM4_CHECK_MA20:
            c2 = config.SYSTEM4_MA20_MIN <= ndx_vs_ma20 <= config.SYSTEM4_MA20_MAX
            conditions[f"MA20 between {config.SYSTEM4_MA20_MIN}% and {config.SYSTEM4_MA20_MAX}%"] = c2
        
        if config.SYSTEM4_CHECK_ROC5_IMPROVING:
            c3 = (roc_5d_prev < config.SYSTEM4_ROC5_PREV_THRESHOLD) and (roc_5d > roc_5d_prev)
            conditions[f"ROC 5d improving (prev < {config.SYSTEM4_ROC5_PREV_THRESHOLD}%, now better)"] = c3
        
        if config.SYSTEM4_CHECK_ROC20:
            c4 = roc_20d > config.SYSTEM4_ROC20_RECOVERY_MIN
            conditions[f"ROC 20d recovering (> {config.SYSTEM4_ROC20_RECOVERY_MIN}%)"] = c4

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
            return (f"Recovery signal — momentum turning: "
                    f"MA250 {signals['ndx_vs_ma250_pct']:+.1f}%, "
                    f"MA20 {signals['ndx_vs_ma20_pct']:+.1f}%, "
                    f"ROC 5d improving {signals['roc_5d_prev']:+.1f}% → {signals['roc_5d']:+.1f}%")
        if not conditions:
            return "All conditions disabled in config"
        failed = [k for k, v in conditions.items() if not v]
        return f"Failed: {', '.join(failed)}"

    def _log(self, signals: dict, conditions: dict, fired: bool):
        status = "FIRED" if fired else "silent"
        print(f"\n[System 4 — Mean Rev Long #3] {status}")
        
        if not conditions:
            print(f"  ⚠️  All conditions disabled in config")
            return
        
        if config.SYSTEM4_CHECK_MA250:
            c = conditions.get(f"MA250 between {config.SYSTEM4_MA250_MIN}% and {config.SYSTEM4_MA250_MAX}%", False)
            print(f"  NDX vs MA250        : {signals['ndx_vs_ma250_pct']:+.2f}%   need {config.SYSTEM4_MA250_MIN}% to {config.SYSTEM4_MA250_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM4_CHECK_MA20:
            c = conditions.get(f"MA20 between {config.SYSTEM4_MA20_MIN}% and {config.SYSTEM4_MA20_MAX}%", False)
            print(f"  NDX vs MA20         : {signals['ndx_vs_ma20_pct']:+.2f}%   need {config.SYSTEM4_MA20_MIN}% to {config.SYSTEM4_MA20_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM4_CHECK_ROC5_IMPROVING:
            roc5_improving = (signals["roc_5d_prev"] < config.SYSTEM4_ROC5_PREV_THRESHOLD and
                            signals["roc_5d"] > signals["roc_5d_prev"])
            print(f"  ROC 5d improving    : prev={signals['roc_5d_prev']:+.2f}% → today={signals['roc_5d']:+.2f}%  {'✓' if roc5_improving else '✗'}")
        
        if config.SYSTEM4_CHECK_ROC20:
            c = conditions.get(f"ROC 20d recovering (> {config.SYSTEM4_ROC20_RECOVERY_MIN}%)", False)
            print(f"  ROC 20d recovering  : {signals['roc_20d']:+.2f}%   need > {config.SYSTEM4_ROC20_RECOVERY_MIN}%  {'✓' if c else '✗'}")
