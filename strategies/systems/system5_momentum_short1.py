"""
strategies/systems/system5_momentum_short1.py

System 5 — Momentum Short #1 [REDESIGNED]
Signal : SQQQ

Entry conditions (configurable via config.py):
  1. NDX between MA250 min/max (SYSTEM5_MA250_MIN to SYSTEM5_MA250_MAX)
  2. NDX between MA20 min/max (SYSTEM5_MA20_MIN to SYSTEM5_MA20_MAX)
  3. MA20 < MA250 (KEY: trend broken to downside - SYSTEM5_MA20_BELOW_MA250)
  4. ROC 5-day < threshold (SYSTEM5_ROC5_MAX)
  5. ROC 20-day < threshold (SYSTEM5_ROC20_MAX)

Each condition can be toggled on/off via SYSTEM5_CHECK_* flags in config.py
"""

import config
from risk.position_sizer import SystemResult


class System5MomentumShort1:

    SIGNAL    = "SQQQ"
    SYSTEM_ID = 5

    def evaluate(self, signals: dict) -> SystemResult:
        if not config.SYSTEM5_ENABLED:
            return SystemResult(
                system_id=self.SYSTEM_ID,
                signal=self.SIGNAL,
                raw_size=0.0,
                fired=False,
                reason="System 5 disabled in config"
            )

        ndx_vs_ma250 = signals["ndx_vs_ma250_pct"]
        ndx_vs_ma20  = signals["ndx_vs_ma20_pct"]
        roc_5d       = signals["roc_5d"]
        roc_20d      = signals["roc_20d"]
        
        # Get actual MA values to check MA20 < MA250
        ma20_value  = signals.get("ma20", 0.0)
        ma250_value = signals.get("ma250", 0.0)

        # ── Check each condition (only if enabled in config) ────────
        conditions = {}
        
        if config.SYSTEM5_CHECK_MA250:
            c1 = config.SYSTEM5_MA250_MIN <= ndx_vs_ma250 <= config.SYSTEM5_MA250_MAX
            conditions[f"MA250 between {config.SYSTEM5_MA250_MIN}% and {config.SYSTEM5_MA250_MAX}%"] = c1
        
        if config.SYSTEM5_CHECK_MA20:
            c2 = config.SYSTEM5_MA20_MIN <= ndx_vs_ma20 <= config.SYSTEM5_MA20_MAX
            conditions[f"MA20 between {config.SYSTEM5_MA20_MIN}% and {config.SYSTEM5_MA20_MAX}%"] = c2
        
        # KEY NEW CONDITION: MA20 must be below MA250 (trend broken)
        if config.SYSTEM5_CHECK_MA20_POSITION:
            ma20_below_ma250 = ma20_value < ma250_value
            conditions["MA20 < MA250 (downtrend)"] = ma20_below_ma250
        
        if config.SYSTEM5_CHECK_ROC5:
            c3 = roc_5d < config.SYSTEM5_ROC5_MAX
            conditions[f"ROC 5d < {config.SYSTEM5_ROC5_MAX}%"] = c3
        
        if config.SYSTEM5_CHECK_ROC20:
            c4 = roc_20d < config.SYSTEM5_ROC20_MAX
            conditions[f"ROC 20d < {config.SYSTEM5_ROC20_MAX}%"] = c4

        fired = len(conditions) > 0 and all(conditions.values())

        ma20_below = ma20_value < ma250_value if ma20_value and ma250_value else False
        self._log(signals, conditions, fired, ma20_below)
        reason = self._reason(conditions, fired, signals, ma20_below)
        
        return SystemResult(
            system_id=self.SYSTEM_ID,
            signal=self.SIGNAL,
            raw_size=0.0,
            fired=fired,
            reason=reason,
        )

    def _reason(self, conditions: dict, fired: bool, signals: dict, ma20_below: bool) -> str:
        if fired:
            return (f"Momentum short confirmed — MA250 {signals['ndx_vs_ma250_pct']:+.1f}%, "
                    f"MA20 {signals['ndx_vs_ma20_pct']:+.1f}%, "
                    f"MA20<MA250: {ma20_below}, "
                    f"ROC 5d: {signals['roc_5d']:+.1f}%, 20d: {signals['roc_20d']:+.1f}%")
        if not conditions:
            return "All conditions disabled in config"
        failed = [k for k, v in conditions.items() if not v]
        return f"Failed: {', '.join(failed)}"

    def _log(self, signals: dict, conditions: dict, fired: bool, ma20_below: bool):
        status = "FIRED" if fired else "silent"
        print(f"\n[System 5 — Momentum Short #1] {status}")
        
        if not conditions:
            print(f"  ⚠️  All conditions disabled in config")
            return
        
        if config.SYSTEM5_CHECK_MA250:
            c = conditions.get(f"MA250 between {config.SYSTEM5_MA250_MIN}% and {config.SYSTEM5_MA250_MAX}%", False)
            print(f"  NDX vs MA250 : {signals['ndx_vs_ma250_pct']:+.2f}%   need {config.SYSTEM5_MA250_MIN}% to {config.SYSTEM5_MA250_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM5_CHECK_MA20:
            c = conditions.get(f"MA20 between {config.SYSTEM5_MA20_MIN}% and {config.SYSTEM5_MA20_MAX}%", False)
            print(f"  NDX vs MA20  : {signals['ndx_vs_ma20_pct']:+.2f}%   need {config.SYSTEM5_MA20_MIN}% to {config.SYSTEM5_MA20_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM5_CHECK_MA20_POSITION:
            c = conditions.get("MA20 < MA250 (downtrend)", False)
            ma20 = signals.get("ma20", 0.0)
            ma250 = signals.get("ma250", 0.0)
            print(f"  MA20 < MA250 : MA20={ma20:.2f} MA250={ma250:.2f}  {'✓' if c else '✗'}")
        
        if config.SYSTEM5_CHECK_ROC5:
            c = conditions.get(f"ROC 5d < {config.SYSTEM5_ROC5_MAX}%", False)
            print(f"  ROC 5d       : {signals['roc_5d']:+.2f}%   need < {config.SYSTEM5_ROC5_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM5_CHECK_ROC20:
            c = conditions.get(f"ROC 20d < {config.SYSTEM5_ROC20_MAX}%", False)
            print(f"  ROC 20d      : {signals['roc_20d']:+.2f}%   need < {config.SYSTEM5_ROC20_MAX}%  {'✓' if c else '✗'}")
