"""
strategies/systems/system1_momentum_long.py

System 1 — Momentum Long
Signal : TQQQ
Size   : 50–90% (driven by MA250 distance, handled by position sizer)

Entry conditions (configurable via config.py):
  1. NDX > MA250 (threshold: SYSTEM1_MA250_MIN)
  2. NDX between MA20 min/max (SYSTEM1_MA20_MIN to SYSTEM1_MA20_MAX)
  3. ROC 5-day > threshold (SYSTEM1_ROC5_MIN)
  4. ROC 20-day > threshold (SYSTEM1_ROC20_MIN)

Each condition can be toggled on/off via SYSTEM1_CHECK_* flags in config.py
"""

import config
from risk.position_sizer import SystemResult


class System1MomentumLong:

    SIGNAL    = "TQQQ"
    SYSTEM_ID = 1

    def evaluate(self, signals: dict) -> SystemResult:
        """
        Evaluate System 1 against today's market signals.
        All thresholds and condition toggles are read from config.py

        Args:
            signals: dict from NDXSignals.get()

        Returns:
            SystemResult — fired=True if all enabled conditions met
        """
        # Check if system is globally disabled
        if not config.SYSTEM1_ENABLED:
            return SystemResult(
                system_id=self.SYSTEM_ID,
                signal=self.SIGNAL,
                raw_size=0.0,
                fired=False,
                reason="System 1 disabled in config"
            )

        ndx_vs_ma250 = signals["ndx_vs_ma250_pct"]
        ndx_vs_ma20  = signals["ndx_vs_ma20_pct"]
        roc_5d       = signals["roc_5d"]
        roc_20d      = signals["roc_20d"]

        # ── Check each condition (only if enabled in config) ────────
        conditions = {}
        
        if config.SYSTEM1_CHECK_MA250:
            c1 = ndx_vs_ma250 > config.SYSTEM1_MA250_MIN
            conditions[f"MA250 > +{config.SYSTEM1_MA250_MIN}%"] = c1
        
        if config.SYSTEM1_CHECK_MA20:
            c2 = config.SYSTEM1_MA20_MIN <= ndx_vs_ma20 <= config.SYSTEM1_MA20_MAX
            conditions[f"MA20 between +{config.SYSTEM1_MA20_MIN}% and +{config.SYSTEM1_MA20_MAX}%"] = c2
        
        if config.SYSTEM1_CHECK_ROC5:
            c3 = roc_5d > config.SYSTEM1_ROC5_MIN
            conditions[f"ROC 5d > +{config.SYSTEM1_ROC5_MIN}%"] = c3
        
        if config.SYSTEM1_CHECK_ROC20:
            c4 = roc_20d > config.SYSTEM1_ROC20_MIN
            conditions[f"ROC 20d > +{config.SYSTEM1_ROC20_MIN}%"] = c4

        # System fires only if ALL enabled conditions are met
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

    # ── Logging ──────────────────────────────────────────────────────────

    def _reason(self, conditions: dict, fired: bool, signals: dict) -> str:
        if fired:
            return (f"Momentum long confirmed — NDX {signals['ndx_vs_ma250_pct']:+.1f}% vs MA250, "
                    f"{signals['ndx_vs_ma20_pct']:+.1f}% vs MA20, "
                    f"ROC 5d: {signals['roc_5d']:+.1f}%, 20d: {signals['roc_20d']:+.1f}%")
        if not conditions:
            return "All conditions disabled in config"
        failed = [k for k, v in conditions.items() if not v]
        return f"Failed: {', '.join(failed)}"

    def _log(self, signals: dict, conditions: dict, fired: bool):
        status = "FIRED" if fired else "silent"
        print(f"\n[System 1 — Momentum Long] {status}")
        
        if not conditions:
            print(f"  ⚠️  All conditions disabled in config")
            return
        
        if config.SYSTEM1_CHECK_MA250:
            c = conditions.get(f"MA250 > +{config.SYSTEM1_MA250_MIN}%", False)
            print(f"  NDX vs MA250 : {signals['ndx_vs_ma250_pct']:+.2f}%   need > +{config.SYSTEM1_MA250_MIN}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM1_CHECK_MA20:
            c = conditions.get(f"MA20 between +{config.SYSTEM1_MA20_MIN}% and +{config.SYSTEM1_MA20_MAX}%", False)
            print(f"  NDX vs MA20  : {signals['ndx_vs_ma20_pct']:+.2f}%   need +{config.SYSTEM1_MA20_MIN}% to +{config.SYSTEM1_MA20_MAX}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM1_CHECK_ROC5:
            c = conditions.get(f"ROC 5d > +{config.SYSTEM1_ROC5_MIN}%", False)
            print(f"  ROC 5d       : {signals['roc_5d']:+.2f}%   need > +{config.SYSTEM1_ROC5_MIN}%  {'✓' if c else '✗'}")
        
        if config.SYSTEM1_CHECK_ROC20:
            c = conditions.get(f"ROC 20d > +{config.SYSTEM1_ROC20_MIN}%", False)
            print(f"  ROC 20d      : {signals['roc_20d']:+.2f}%   need > +{config.SYSTEM1_ROC20_MIN}%  {'✓' if c else '✗'}")
