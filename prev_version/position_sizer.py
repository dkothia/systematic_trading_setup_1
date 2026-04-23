"""
risk/position_sizer.py — Whitelight-compatible position sizing

OLD approach (binary bot):
    Signal → apply VIX scalar → apply confidence scalar → fixed %

NEW approach (Whitelight):
    Each of 7 systems fires independently with a size based on MA250 distance
    TQQQ systems sum up, SQQQ systems sum up
    Net = TQQQ_total - SQQQ_total → determines final position
    VIX acts as a global overlay AFTER net is calculated
    Circuit breaker halts all trading if drawdown exceeds threshold
    
    REGIME KILL SWITCHES (prevents 2022-style losses):
    - Bull regime required for mean reversion (SYS 2/3/4)
    - VIX panic mode disables risky systems and caps exposure
"""

import config


class SystemResult:
    """
    Returned by each of the 7 systems when evaluated.
    Carries the signal direction and the raw size before any overlays.
    """
    def __init__(self, system_id: int, signal: str, raw_size: float, fired: bool, reason: str = ""):
        self.system_id = system_id
        self.signal    = signal
        self.raw_size  = raw_size
        self.fired     = fired
        self.reason    = reason

    def __repr__(self):
        status = f"FIRED ({self.signal} {self.raw_size:.0%})" if self.fired else "silent"
        return f"System {self.system_id}: {status} — {self.reason}"


class PositionSizer:
    """
    Whitelight-compatible position sizer.

    How it works:
      1. Receives results from all 7 systems
      2. Sums TQQQ scores and SQQQ scores separately
      3. Calculates net position (TQQQ - SQQQ)
      4. Applies VIX overlay to scale down in high-volatility environments
      5. Enforces hard position limits
      6. Checks circuit breaker
      7. Returns final dollar amount and direction

    Position size per system is driven by distance from MA250:
      < 5%   -> 30%
      5-10%  -> 50%
      10-15% -> 70%
      > 15%  -> 90%

    Systems 3 and 7 (counter-trend) are always capped at 30%.
    """

    MA250_SIZE_TABLE = [
        (5,   0.40),   # boost baseline
        (10,  0.55),
        (15,  0.65),
        (999, 0.75),   # cap max lower
    ]

    COUNTER_TREND_SYSTEMS = {3, 7}
    COUNTER_TREND_CAP     = 0.30
    MAX_POSITION          = 0.90
    MIN_POSITION          = 0.10

    # Persistence boost multipliers (rewards sustained trends)
    PERSISTENCE_BOOST = {
        'short': 1.0,   # < 60 days above MA250
        'medium': 1.2,  # 60-120 days above MA250
        'long': 1.4,    # > 120 days above MA250
    }
    
    ALIGNMENT_BOOST = 1.25  # When MA50 > MA100 > MA250 AND all slopes positive
    MAX_POSITION_WITH_BOOST = 0.80  # Cap at 80% for safety in 3x ETF

    def __init__(self, circuit_breaker_pct: float = 0.20, disable_circuit_breaker: bool = False):
        self.circuit_breaker_pct  = circuit_breaker_pct
        self.peak_portfolio_value = None
        self.circuit_broken       = False
        self.disable_circuit_breaker = disable_circuit_breaker  # For backtesting

    def size_from_ma250_distance(self, distance_pct: float, system_id: int, signals: dict = None) -> float:
        """
        Calculate position size based on MA250 distance + persistence + alignment.
        
        Step 1: Get base size from MA250 distance table
        Step 2: Apply persistence boost (days above MA250)
        Step 3: Apply alignment boost (MA structure + slopes)
        Step 4: Cap at 0.80 for safety in 3x ETF
        """
        # Apply system-specific position caps first
        system_caps = {
            2: getattr(config, 'SYSTEM2_MAX_POSITION_SIZE', 0.50),
            3: getattr(config, 'SYSTEM3_MAX_POSITION_SIZE', 0.20),
            4: getattr(config, 'SYSTEM4_MAX_POSITION_SIZE', 0.30),
            5: getattr(config, 'SYSTEM5_MAX_POSITION_SIZE', 0.50),
            6: getattr(config, 'SYSTEM6_MAX_POSITION_SIZE', 0.30),
            7: getattr(config, 'SYSTEM7_MAX_POSITION_SIZE', 0.15),
        }
        
        # If system has a specific cap, use it (no boost for tactical systems)
        if system_id in system_caps:
            return system_caps[system_id]
        
        # ── Step 1: Base Size from MA250 Distance ──────────────────────
        dist = abs(distance_pct)
        base_size = 0.90  # default
        
        for threshold, size in self.MA250_SIZE_TABLE:
            if dist < threshold:
                base_size = size
                break
        
        print(f"[Sizer] Base size from MA250 distance ({dist:.1f}%): {base_size:.0%}")
        
        # ── Step 2: Persistence Boost (Days Above MA250) ────────────────
        persistence_boost = 1.0
        if signals and system_id == 1:  # Only apply to System 1 (momentum)
            days_above_ma250 = signals.get('days_above_ma250', 0)
            
            if days_above_ma250 > 120:
                persistence_boost = self.PERSISTENCE_BOOST['long']
                print(f"[Sizer] 🚀 Long persistence ({days_above_ma250} days above MA250) → {persistence_boost:.0%} boost")
            elif days_above_ma250 > 60:
                persistence_boost = self.PERSISTENCE_BOOST['medium']
                print(f"[Sizer] ✓ Medium persistence ({days_above_ma250} days above MA250) → {persistence_boost:.0%} boost")
            else:
                print(f"[Sizer] ○ Short persistence ({days_above_ma250} days above MA250) → no boost")
        
        # ── Step 3: Alignment Boost (MA Structure + Slopes) ────────────
        alignment_boost = 1.0
        if signals and system_id == 1:
            ma50 = signals.get('ma50', 0)
            ma100 = signals.get('ma100', 0)
            ma250 = signals.get('ma250', 0)
            ma50_slope = signals.get('ma50_slope', 0)
            ma100_slope = signals.get('ma100_slope', 0)
            ma250_slope = signals.get('ma250_slope', 0)
            
            # Check: MA50 > MA100 > MA250 AND all slopes positive
            ma_aligned = ma50 > ma100 > ma250
            all_slopes_positive = (ma50_slope > 0 and ma100_slope > 0 and ma250_slope > 0)
            
            if ma_aligned and all_slopes_positive:
                alignment_boost = self.ALIGNMENT_BOOST
                print(f"[Sizer] ⭐ Perfect alignment (MA50 {ma50:.0f} > MA100 {ma100:.0f} > MA250 {ma250:.0f}, all slopes +) → {alignment_boost:.0%} boost")
            elif ma_aligned:
                print(f"[Sizer] ○ MA aligned but not all slopes positive")
            else:
                print(f"[Sizer] ○ MA alignment broken")
        
        # ── Step 4: Calculate Final Size ────────────────────────────────
        final_size = base_size * persistence_boost * alignment_boost
        final_size = min(final_size, self.MAX_POSITION_WITH_BOOST)
        
        if signals and system_id == 1:
            print(f"[Sizer] 📊 Final: {base_size:.0%} × {persistence_boost:.2f} × {alignment_boost:.2f} = {final_size:.0%}")
        
        return final_size

    def calculate_net_position(
        self,
        system_results:  list,
        portfolio_value: float,
        vix:             float,
        dist_ma250_pct:  float,
        signals:         dict = None,  # Need full signal data for regime checks
    ) -> dict:
        """
        Calculate net position with regime and volatility kill switches.
        
        NEW SAFETY FEATURES:
        1. Regime Kill Switch: Disable mean reversion in bear markets
        2. Volatility Kill Switch: Cap/disable systems when VIX > 30
        """
        self._update_peak(portfolio_value)

        # Skip circuit breaker check if disabled (for backtesting)
        if not self.disable_circuit_breaker and self.circuit_broken:
            print("[Sizer] Circuit breaker ACTIVE — no trades.")
            return self._result("CASH", 0.0, 0.0, 0.0, 0.0, 1.0, [], blocked=True)

        # ═══════════════════════════════════════════════════════════
        # 🚨 REGIME KILL SWITCH: Disable mean reversion in bear markets
        # ═══════════════════════════════════════════════════════════
        in_bull_regime = True
        if signals and config.REQUIRE_BULL_REGIME_FOR_MEAN_REV:
            # Check if MA20 > MA250 (bull regime)
            ma20 = signals.get("ma20", 0)
            ma250 = signals.get("ma250", 0)
            in_bull_regime = ma20 > ma250
            
            if not in_bull_regime:
                print(f"[Sizer] ⚠️  BEAR REGIME DETECTED (MA20 {ma20:.0f} < MA250 {ma250:.0f})")
                print(f"[Sizer] Disabling mean reversion systems: {config.BULL_REGIME_SYSTEMS}")
                # Filter out mean reversion systems
                system_results = [s for s in system_results 
                                if s.system_id not in config.BULL_REGIME_SYSTEMS or not s.fired]

        # ═══════════════════════════════════════════════════════════
        # 🚨 VOLATILITY KILL SWITCH: Reduce exposure during VIX panic
        # ═══════════════════════════════════════════════════════════
        vix_panic_mode = False
        if config.ENABLE_VOLATILITY_CAPS and vix > config.VIX_PANIC_THRESHOLD:
            vix_panic_mode = True
            print(f"[Sizer] 🚨 VIX PANIC MODE (VIX {vix:.1f} > {config.VIX_PANIC_THRESHOLD})")
            print(f"[Sizer] Disabling systems: {config.VIX_PANIC_DISABLE_SYSTEMS}")
            # Filter out panic-disabled systems
            system_results = [s for s in system_results 
                            if s.system_id not in config.VIX_PANIC_DISABLE_SYSTEMS or not s.fired]

        tqqq_score    = 0.0
        sqqq_score    = 0.0
        fired_systems = []

        for sys in system_results:
            if not sys.fired:
                continue
            fired_systems.append(sys.system_id)
            size = self.size_from_ma250_distance(dist_ma250_pct, sys.system_id, signals)
            
            # Apply VIX panic cap to SYSTEM1 if in panic mode
            if vix_panic_mode and sys.system_id == 1 and sys.signal == "TQQQ":
                original_size = size
                size = min(size, config.VIX_PANIC_CAP_SYSTEM1)
                if size < original_size:
                    print(f"[Sizer] VIX PANIC: Capping System 1 from {original_size:.0%} to {size:.0%}")
            
            if sys.signal == "TQQQ":
                tqqq_score += size
                print(f"[Sizer] System {sys.system_id} -> TQQQ +{size:.0%}")
            elif sys.signal == "SQQQ":
                sqqq_score += size
                print(f"[Sizer] System {sys.system_id} -> SQQQ +{size:.0%}")

        print(f"[Sizer] Raw — TQQQ: {tqqq_score:.0%} | SQQQ: {sqqq_score:.0%}")

        net = tqqq_score - sqqq_score

        if net > 0:
            signal  = "TQQQ"
            net_pct = min(net, self.MAX_POSITION)
        elif net < 0:
            signal  = "SQQQ"
            net_pct = min(abs(net), self.MAX_POSITION)
        else:
            print("[Sizer] Signals cancel perfectly -> CASH")
            return self._result("CASH", 0.0, 0.0, tqqq_score, sqqq_score, 1.0, fired_systems)

        vix_scalar = self._vix_scalar(vix)
        net_pct    = net_pct * vix_scalar

        if net_pct < self.MIN_POSITION:
            print(f"[Sizer] Net {net_pct:.1%} below minimum -> CASH")
            return self._result("CASH", 0.0, 0.0, tqqq_score, sqqq_score, vix_scalar, fired_systems)

        dollar_amount = round(portfolio_value * net_pct, 2)

        self._log(portfolio_value, vix, tqqq_score, sqqq_score,
                  net_pct, vix_scalar, signal, dollar_amount, fired_systems)

        return self._result(signal, net_pct, dollar_amount,
                            tqqq_score, sqqq_score, vix_scalar, fired_systems)

    def get_share_count(self, dollar_amount: float, price: float) -> int:
        if price <= 0:
            return 0
        shares = int(dollar_amount / price)
        print(f"[Sizer] ${dollar_amount:,.2f} / ${price:.2f} = {shares} shares")
        return shares

    def calculate_adjustment(
        self,
        current_signal:  str,
        current_pct:     float,
        new_signal:      str,
        new_pct:         float,
        portfolio_value: float,
        current_price:   float,
    ) -> dict:
        if current_signal != new_signal and new_signal != "CASH":
            return {
                "action":  "SWITCH",
                "close":   current_signal,
                "open":    new_signal,
                "new_pct": new_pct,
                "shares":  self.get_share_count(portfolio_value * new_pct, current_price)
            }
        if new_signal == "CASH":
            return {"action": "SELL_ALL", "close": current_signal}

        diff   = (portfolio_value * new_pct) - (portfolio_value * current_pct)
        if abs(diff) < 50:
            return {"action": "HOLD", "reason": "Change too small (<$50)"}

        shares = self.get_share_count(abs(diff), current_price)
        return {
            "action":  "BUY" if diff > 0 else "SELL",
            "symbol":  current_signal,
            "shares":  shares,
            "dollars": abs(diff)
        }

    def _vix_scalar(self, vix: float) -> float:
        """
        VIX secondary safety overlay applied AFTER system net is calculated.

        VIX < 15:    100% — no reduction
        VIX 15-20:    90% — mild
        VIX 20-25:    75% — moderate
        VIX 25-30:    55% — significant
        VIX 30-40:    35% — heavy
        VIX > 40:     20% — extreme panic
        """
        if vix < 15:   scalar = 1.00
        elif vix < 20: scalar = 0.90
        elif vix < 25: scalar = 0.75
        elif vix < 30: scalar = 0.55
        elif vix < 40: scalar = 0.35
        else:          scalar = 0.20
        print(f"[Sizer] VIX {vix:.1f} -> overlay: {scalar:.0%}")
        return scalar

    def check_circuit_breaker(self, portfolio_value: float) -> bool:
        self._update_peak(portfolio_value)
        return self.circuit_broken

    def reset_circuit_breaker(self):
        self.circuit_broken       = False
        self.peak_portfolio_value = None
        print("[Sizer] Circuit breaker reset.")

    def get_current_drawdown(self, portfolio_value: float) -> float:
        if not self.peak_portfolio_value:
            return 0.0
        return round((portfolio_value - self.peak_portfolio_value)
                     / self.peak_portfolio_value, 4)

    def _update_peak(self, portfolio_value: float):
        if self.peak_portfolio_value is None:
            self.peak_portfolio_value = portfolio_value
        if portfolio_value > self.peak_portfolio_value:
            self.peak_portfolio_value = portfolio_value
        
        # Skip circuit breaker logic entirely if disabled
        if self.disable_circuit_breaker:
            return
        
        current_drawdown = self.get_current_drawdown(portfolio_value)
        
        # Trip circuit breaker if drawdown exceeds threshold
        if current_drawdown <= -self.circuit_breaker_pct:
            if not self.circuit_broken:
                print(f"[Sizer] ⚠️  CIRCUIT BREAKER TRIPPED — drawdown exceeds -{self.circuit_breaker_pct:.0%}")
                print(f"[Sizer] Resetting peak to allow recovery from trough")
                # Reset peak to current value so drawdown can recover from here
                # Without this, the portfolio stuck in cash can never recover to the old peak
                self.peak_portfolio_value = portfolio_value
            self.circuit_broken = True
        
        # Auto-reset circuit breaker when portfolio has recovered sufficiently
        # Since we reset peak when CB triggered, any growth from the trough counts as recovery
        elif self.circuit_broken and current_drawdown > -0.05:
            print(f"[Sizer] ✅ CIRCUIT BREAKER AUTO-RESET — portfolio recovered {current_drawdown:.1%} from trough")
            self.circuit_broken = False

    def _result(self, signal, net_pct, dollar_amount, tqqq_score,
                sqqq_score, vix_scalar, fired_systems, blocked=False):
        return {
            "signal":        signal,
            "net_pct":       round(net_pct, 4),
            "dollar_amount": dollar_amount,
            "tqqq_score":    round(tqqq_score, 4),
            "sqqq_score":    round(sqqq_score, 4),
            "vix_scalar":    vix_scalar,
            "fired_systems": fired_systems,
            "blocked":       blocked,
            "cash_pct":      round(1.0 - net_pct, 4),
        }

    def _log(self, pv, vix, tq, sq, net_pct, vix_scalar, signal, dollars, fired):
        dd = self.get_current_drawdown(pv)
        print(f"\n[Sizer] ===================================")
        print(f"[Sizer] Portfolio   : ${pv:>10,.2f}")
        print(f"[Sizer] Drawdown    : {dd:>10.1%}")
        print(f"[Sizer] TQQQ score  : {tq:>10.0%}")
        print(f"[Sizer] SQQQ score  : {sq:>10.0%}")
        print(f"[Sizer] VIX scalar  : {vix_scalar:>10.0%}")
        print(f"[Sizer] Net position: {net_pct:>10.1%}  {signal}")
        print(f"[Sizer] Cash held   : {1-net_pct:>10.1%}")
        print(f"[Sizer] Invest      : ${dollars:>10,.2f}")
        print(f"[Sizer] Systems     : {fired}")
        print(f"[Sizer] ===================================\n")

    def get_status(self, portfolio_value: float) -> dict:
        return {
            "portfolio_value":     portfolio_value,
            "peak_value":          self.peak_portfolio_value,
            "drawdown_pct":        self.get_current_drawdown(portfolio_value) * 100,
            "circuit_broken":      self.circuit_broken,
            "circuit_breaker_pct": self.circuit_breaker_pct * 100,
            "max_position_pct":    self.MAX_POSITION * 100,
            "min_position_pct":    self.MIN_POSITION * 100,
        }


class WhitelightPositionSizer(PositionSizer):
    """
    Alias for PositionSizer for WhitelightStrategy compatibility.
    """
    pass