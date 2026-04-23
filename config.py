# ═══════════════════════════════════════════════════════════════
# config.py — All settings in one place
# Change things here. Never hardcode values inside strategy files.
# ═══════════════════════════════════════════════════════════════


# ─────────────────────────────────────────
# TRADING UNIVERSE
# ─────────────────────────────────────────
LONG_SYMBOL   = "TQQQ"   # 3x leveraged long Nasdaq-100
SHORT_SYMBOL  = "SQQQ"   # 3x leveraged short Nasdaq-100
SIGNAL_SYMBOL = "^NDX"   # Nasdaq-100 raw index — used for ALL signal calculations
                          # NOT QQQ — TQQQ tracks ^NDX directly, not the ETF


# ─────────────────────────────────────────
# ACTIVE STRATEGY
# ─────────────────────────────────────────
ACTIVE_STRATEGY = "whitelight"   # only supported strategy — 7-system Whitelight


# ─────────────────────────────────────────
# WHITELIGHT — SYSTEM THRESHOLDS & CONDITION TOGGLES
# All condition thresholds and enable/disable flags are centralized here.
# System files will read from this config to determine their behavior.
# ─────────────────────────────────────────

# ═════════════════════════════════════════════════════════════════
# 🚨 GLOBAL REGIME & VOLATILITY KILL SWITCHES 🚨
# These override individual systems to prevent 2022-style regime blindness
# ═════════════════════════════════════════════════════════════════

# REGIME KILL SWITCH: Disable mean reversion in bear markets
REQUIRE_BULL_REGIME_FOR_MEAN_REV = True   # If MA20 < MA250, disable SYS 2/3/4
BULL_REGIME_SYSTEMS = [2, 3, 4]           # Systems that require bull regime

# VOLATILITY KILL SWITCH: Reduce exposure during high VIX
ENABLE_VOLATILITY_CAPS = True              # Enable VIX-based system caps
VIX_PANIC_THRESHOLD = 30.0                 # Above this, apply emergency caps
VIX_PANIC_DISABLE_SYSTEMS = [2, 3, 6]     # Disable these systems if VIX > 30
VIX_PANIC_CAP_SYSTEM1 = 0.25               # Cap SYSTEM1 at 25% if VIX > 30

# ═════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════
# SYSTEM 1 — Momentum Long (TQQQ) [REGIME-HARDENED]
# Money maker system - protected from regime deterioration
# ══════════════════════════════════════════════════════════════════
SYSTEM1_ENABLED        = True   # Master toggle for entire system
SYSTEM1_MA250_MIN      = 1.5    # HARDENED: was 0.0 → require CLEAR uptrend
SYSTEM1_MA20_MIN       = -1.5   # HARDENED: was -2.0 → slight weakness allowed
SYSTEM1_MA20_MAX       = 6.0    # WIDENED: was 5.0 → allow normal momentum
SYSTEM1_ROC5_MIN       = 0.0    # HARDENED: was -1.0 → no negative tolerance
SYSTEM1_ROC20_MIN      = 0.5    # HARDENED: was -2.0 → must be net positive medium-term

# Individual condition toggles (set to False to disable a condition)
SYSTEM1_CHECK_MA250    = True
SYSTEM1_CHECK_MA20     = True
SYSTEM1_CHECK_ROC5     = True
SYSTEM1_CHECK_ROC20    = True

# ══════════════════════════════════════════════════════════════════
# SYSTEM 2 — Mean Rev Long #1 (TQQQ) [RISK-CONTROLLED]
# Tactical mean reversion - much tighter regime guard
# WARNING: Mean reversion in 3x ETFs must be extremely selective
# ══════════════════════════════════════════════════════════════════
SYSTEM2_ENABLED        = False
SYSTEM2_MA250_MIN      = -5.0   # TIGHTENED: was -10.0 → tighter regime guard
SYSTEM2_MA250_MAX      = 3.0    # WIDENED: was 5.0 → allow some uptrend
SYSTEM2_MA20_MIN       = -5.0   # TIGHTENED: was -6.0 → don't catch deep knife
SYSTEM2_MA20_MAX       = -2.0   # TIGHTENED: was -1.0 → clearer weakness required
SYSTEM2_ROC5_MAX       = -0.5   # Keep (less aggressive than ROC20)
SYSTEM2_ROC20_MAX      = -3.0   # TIGHTENED: was -2.0 → require real oversold
SYSTEM2_MAX_POSITION_SIZE = 0.25  # NEW: Cap at 25% (was unlimited via MA250 calc)

SYSTEM2_CHECK_MA250    = True   # Now actively checked
SYSTEM2_CHECK_MA20     = True
SYSTEM2_CHECK_ROC5     = True
SYSTEM2_CHECK_ROC20    = True

# ══════════════════════════════════════════════════════════════════
# SYSTEM 3 — Mean Rev Long #2 (TQQQ) [DANGEROUS IN LEVERAGED ETFS]
# Counter-trend system - extremely tight controls
# WARNING: Consider disabling entirely if performance degrades
# ══════════════════════════════════════════════════════════════════
SYSTEM3_ENABLED        = False
SYSTEM3_MA250_MIN      = -6.0   # TIGHTENED: was -12.0 → much tighter regime
SYSTEM3_MA250_MAX      = -1.0   # TIGHTENED: was -2.0 → clearer weakness zone
SYSTEM3_MA20_MIN       = -7.0   # Keep (was -7.0)
SYSTEM3_MA20_MAX       = -3.0   # Keep (reasonable weakness zone)
SYSTEM3_ROC5_MAX       = -3.0   # Keep (was -3.0)
SYSTEM3_ROC20_MAX      = -3.0   # Keep (was -3.0)
SYSTEM3_MAX_POSITION_SIZE = 0.20  # REDUCED: was 0.15 via counter-trend cap → 20% hard cap

SYSTEM3_CHECK_MA250    = True
SYSTEM3_CHECK_MA20     = True
SYSTEM3_CHECK_ROC5     = True
SYSTEM3_CHECK_ROC20    = True

# ══════════════════════════════════════════════════════════════════
# SYSTEM 4 — Mean Rev Long #3 (TQQQ) [TACTICAL SMALL SIZE]
# Special: ROC 5d "improving" condition (momentum fading recovery)
# Better than SYS2/3 but still tactical only - 30% max position
# ══════════════════════════════════════════════════════════════════
SYSTEM4_ENABLED             = True
SYSTEM4_MA250_MIN           = -4.0   # TIGHTENED: was -8.0 → much tighter regime
SYSTEM4_MA250_MAX           = -1.0   # TIGHTENED: was -2.0 → tighter upper bound
SYSTEM4_MA20_MIN            = -6.0   # Keep (was -6.0)
SYSTEM4_MA20_MAX            = -2.0   # Keep (was -2.0)
SYSTEM4_ROC5_PREV_THRESHOLD = -2.0   # Keep (was -2.0)
SYSTEM4_ROC20_RECOVERY_MIN  = -4.0   # TIGHTENED: was -6.0 → require stronger recovery
SYSTEM4_MAX_POSITION_SIZE   = 0.20   # NEW: Enforce 30% tactical size cap

SYSTEM4_CHECK_MA250         = True
SYSTEM4_CHECK_MA20          = True
SYSTEM4_CHECK_ROC5_IMPROVING = True   # Requires ROC 5d to be improving
SYSTEM4_CHECK_ROC20         = True

# ══════════════════════════════════════════════════════════════════
# SYSTEM 5 — Momentum Short #1 (SQQQ) [ANTI-DECAY REDESIGN]
# CRITICAL: 150+ day SQQQ holds = structural decay risk
# New Logic: Shorter trend confirmation + TIME CAP (15 days max)
# ══════════════════════════════════════════════════════════════════
SYSTEM5_ENABLED              = True
SYSTEM5_MA250_MIN            = -15.0  # TIGHTENED: was -20.0 → clearer downtrend
SYSTEM5_MA250_MAX            = -5.0   # TIGHTENED: was -3.0 → stronger regime signal
SYSTEM5_MA20_MIN             = -8.0   # Keep (was -10.0)
SYSTEM5_MA20_MAX             = -3.0   # Keep (was -2.0)
SYSTEM5_MA20_BELOW_MA250     = True   # KEY: 20-day MA must be BELOW 250-day MA (trend switch)
SYSTEM5_ROC5_MAX             = -1.0   # Keep (was -1.0)
SYSTEM5_ROC20_MAX            = -5.0   # TIGHTENED: was -3.0 → require stronger downtrend
SYSTEM5_MAX_POSITION_SIZE    = 0.50   # REDUCED: was 0.70 → more conservative
SYSTEM5_MAX_HOLD_DAYS        = 15     # NEW: CRITICAL - no exceptions, prevents decay exposure

SYSTEM5_CHECK_MA250          = True
SYSTEM5_CHECK_MA20           = True
SYSTEM5_CHECK_MA20_POSITION  = True   # Check if MA20 < MA250 (trend broken)
SYSTEM5_CHECK_ROC5           = True
SYSTEM5_CHECK_ROC20          = True
# ══════════════════════════════════════════════════════════════════
# SYSTEM 6 — Momentum Short #2 (SQQQ) [CHOP-LOSS PREVENTION]
# New Logic: Early deterioration detection (ROC5 getting worse)
# WARNING: Likely caused chop losses - much tighter + time cap
# ══════════════════════════════════════════════════════════════════
SYSTEM6_ENABLED              = True
SYSTEM6_MA250_MIN            = -10.0  # TIGHTENED: was -12.0 → clearer regime
SYSTEM6_MA250_MAX            = -5.0   # TIGHTENED: was -3.0 → stronger signal required
SYSTEM6_MA20_MIN             = -8.0   # Keep (was -8.0)
SYSTEM6_MA20_MAX             = -2.0   # Keep (was -2.0)
SYSTEM6_ROC5_YESTERDAY_MAX   = -1.5   # Keep (was -1.5)
SYSTEM6_ROC5_TODAY_WORSE     = True   # TODAY's ROC5 is MORE negative than yesterday
SYSTEM6_ROC20_MAX            = -4.0   # TIGHTENED: was -3.0 → stronger downtrend required
SYSTEM6_MAX_POSITION_SIZE    = 0.30   # Keep (was 0.60) - more conservative
SYSTEM6_MAX_HOLD_DAYS        = 10     # NEW: 7-10 day max hold to prevent chop losses

SYSTEM6_CHECK_MA250          = True
SYSTEM6_CHECK_MA20           = True
SYSTEM6_CHECK_ROC5_WORSENING = True   # KEY: requires comparison to previous day
SYSTEM6_CHECK_ROC20          = True

# ══════════════════════════════════════════════════════════════════
# SYSTEM 7 — Fade Extremes Short (SQQQ) [BULL-REGIME ONLY]
# New Logic: Fades loss of momentum in overbought rallies
# CRITICAL: Must only fire in bull regime (MA20 > MA250)
# ══════════════════════════════════════════════════════════════════
SYSTEM7_ENABLED              = True
SYSTEM7_MA250_MIN            = 10.0   # HARDENED: was 8.0 → require clear overbought
SYSTEM7_MA250_MAX            = 18.0   # WIDENED: was 12.0 → normal bull trend is 8-12%
SYSTEM7_MA20_MIN             = 3.0    # Keep (was 3.0)
SYSTEM7_MA20_MAX             = 6.0    # Keep (was 6.0)
SYSTEM7_ROC5_MAX             = 0.5    # Keep (was 0.5) - deceleration signal
SYSTEM7_ROC20_MIN            = 2.0    # Keep (was 2.0)
SYSTEM7_ROC20_MAX            = 8.0    # Keep (was 8.0)
SYSTEM7_REQUIRE_MA20_ABOVE_MA250 = True  # NEW: CRITICAL - only fade in bull regime
SYSTEM7_COUNTER_TREND_CAP    = 0.15   # Keep (was 0.15)
SYSTEM7_MAX_POSITION_SIZE    = 0.15   # Keep (was 0.15) - hard ceiling

SYSTEM7_CHECK_MA250          = True
SYSTEM7_CHECK_MA20           = True
SYSTEM7_CHECK_ROC5_DECEL     = True   # KEY: check for momentum LOSS, not extreme
SYSTEM7_CHECK_ROC20          = True
SYSTEM7_CHECK_BULL_REGIME    = True   # NEW: enforce MA20 > MA250 requirement


# ─────────────────────────────────────────
# WHITELIGHT — SIGNAL PARAMETERS
# Settings used by strategies/signals.py (NDXSignals)
# ─────────────────────────────────────────
BB_PERIOD             = 20      # Bollinger Band period (matches MA20)
BB_STD_DEV            = 2.0     # standard deviations (covers ~95% of price action)
MA20_PERIOD           = 20      # short-term moving average
MA250_PERIOD          = 250     # long-term moving average
BB_RIDING_DAYS        = 3       # consecutive days required to qualify as "riding" a band
NDX_DATA_PERIOD       = "400d"  # how far back to fetch NDX data (needs 250+ for MA250)


# ─────────────────────────────────────────
# POSITION SIZING
# Settings used by risk/position_sizer.py (WhitelightPositionSizer)
# ─────────────────────────────────────────

# MA250 distance → position size (applied per fired system)
# < 5%   → 30%  |  5–10% → 50%  |  10–15% → 70%  |  > 15% → 90%
MAX_POSITION_SIZE     = 0.90    # hard ceiling — never exceed 90% of portfolio
MIN_POSITION_SIZE     = 0.10    # below this after VIX overlay → go to CASH

# Counter-trend systems (3 and 7) are always capped here
COUNTER_TREND_CAP     = 0.15    # Systems 3 & 7 max position regardless of MA250 distance (REVISED: was 0.30)


# ─────────────────────────────────────────
# VIX OVERLAY
# Applied AFTER net position is calculated — secondary safety layer
# VIX < 15 → 100%  |  15–20 → 90%  |  20–25 → 75%
# VIX 25–30 → 55%  |  30–40 → 35%  |  > 40 → 20%
# ─────────────────────────────────────────
# (thresholds are hardcoded in position_sizer.py _vix_scalar method)


# ─────────────────────────────────────────
# RISK MANAGEMENT
# ─────────────────────────────────────────
STOP_LOSS_PCT         = 0.10    # close position if it drops 10% from entry
CIRCUIT_BREAKER_PCT   = 0.50    # halt ALL trading if portfolio drops 50% from peak (RELAXED for backtesting)
                                 # was 0.20 (-20%) but this caused infinite loop in 2018 crash
                                 # manual reset required via reset_circuit_breaker()


# ─────────────────────────────────────────
# EXECUTION TIMING
# ─────────────────────────────────────────
TRADE_TIME            = "15:50"  # 3:50pm ET — 10 mins before market close
                                  # Whitelight is an EOD strategy — signals are based
                                  # on the full day's price action
                                  # AWS Lambda cron: cron(50 20 ? * MON-FRI *)
TIMEZONE              = "US/Eastern"
EOD_CUTOFF_MINS       = 5        # skip trade if less than 5 mins to market close
                                  # prevents partial fills from cut-off orders
ORDER_FILL_TIMEOUT    = 120      # seconds to wait for order fill confirmation


# ─────────────────────────────────────────
# BACKTESTING
# ─────────────────────────────────────────
BACKTEST_START        = "2011-01-01"   # Full historical test (10 years)
BACKTEST_END          = "2024-12-31"   # Through current period
BACKTEST_CAPITAL      = 10_000.0       # starting capital ($)
SLIPPAGE              = 0.001          # simulated slippage per trade (0.1%)


# ─────────────────────────────────────────
# NOTIFICATIONS
# ─────────────────────────────────────────
NOTIFY_ON_TRADE       = True     # alert every time a trade is placed
NOTIFY_DAILY_SUMMARY  = True     # end-of-day portfolio summary
NOTIFY_ON_ERROR       = True     # alert if bot crashes
NOTIFICATION_CHANNEL  = "email"  # "email" | "sns" | "both" | "none"


# ─────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────
LOG_DIR               = "logs"
TRADES_LOG            = f"{LOG_DIR}/trades.csv"
SIGNALS_LOG           = f"{LOG_DIR}/signals.csv"
ERRORS_LOG            = f"{LOG_DIR}/errors.log"