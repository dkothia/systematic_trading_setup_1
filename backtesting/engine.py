import pandas as pd
import numpy as np
import yfinance as yf
from datetime import timedelta
from data.fetcher import DataFetcher
import config


class BacktestEngine:
    """
    Simulates running any strategy against historical data.
    Loops through every trading day, generates signals, and
    tracks portfolio value as if trades were placed in real life.
    """

    SLIPPAGE = 0.001  # 0.1% slippage per trade (realistic estimate)

    def __init__(self, strategy, starting_capital: float = 10000.0):
        """
        Args:
            strategy:          any strategy object (MA,         print("-" * 80)
        print(f"{'TOTAL':<25} {total_fires:<8} {'':<8} {'':<8} {total_trades:<8}")
        print("=" * 80)
        print(f"Note: 'Fires' = days system met its conditions")
        print(f"      'Trades' = entry contributions (multiple systems can fire simultaneously)")
        print(f"      'Total unique entries' shown in Trade-by-Trade table above")
        print("=" * 80)ombined, etc.)
            starting_capital:  how much fake money to start with
        """
        self.strategy        = strategy
        self.starting_capital = starting_capital
        self.fetcher         = DataFetcher()

    def run(self, start_date: str, end_date: str) -> dict:
        """
        Main entry point. Runs the full backtest.

        Args:
            start_date: "2015-01-01" (EVALUATION window start)
            end_date:   "2024-01-01"

        Returns:
            results dict with portfolio history, trades, and metrics
        """
        # ── INDICATOR WARM-UP PERIOD ──────────────────────────────
        # Load data earlier than start_date to warm up MA250 and other indicators
        # This ensures indicators are accurate from day 1 of evaluation
        warmup_days = config.MA250_PERIOD + 50  # 300 trading days (~14 months)
        data_start = pd.Timestamp(start_date) - pd.Timedelta(days=warmup_days * 1.5)  # calendar days buffer
        data_start_str = data_start.strftime("%Y-%m-%d")
        
        print(f"\n{'='*60}")
        print(f"  BACKTEST: {self.strategy.get_name()}")
        print(f"  Data Load:    {data_start_str} (warm-up)")
        print(f"  Evaluation:   {start_date} → {end_date}")
        print(f"  Capital:      ${self.starting_capital:,.2f}")
        print(f"{'='*60}\n")

        # ── 1. Download all data upfront (including warm-up period) ──────────────────────────
        print(f"[Engine] Downloading historical data (including {warmup_days}-day warm-up)...")
        ndx_df  = self.fetcher.get_historical_data("^NDX", data_start_str, end_date)
        vix_df  = self.fetcher.get_vix_history(data_start_str, end_date)
        tqqq_df = self.fetcher.get_historical_data("TQQQ", data_start_str, end_date)
        sqqq_df = self.fetcher.get_historical_data("SQQQ", data_start_str, end_date)

        # Align all dataframes to the same dates
        common_dates = ndx_df.index.intersection(tqqq_df.index).intersection(sqqq_df.index).intersection(vix_df.index)
        ndx_df  = ndx_df.loc[common_dates]
        vix_df  = vix_df.loc[common_dates]
        tqqq_df = tqqq_df.loc[common_dates]
        sqqq_df = sqqq_df.loc[common_dates]

        print(f"[Engine] Running on {len(common_dates)} trading days...\n")

        # ── 2. Initialize tracking variables ──────────────────────
        cash             = self.starting_capital
        shares           = 0.0
        current_position = "CASH"   # TQQQ, SQQQ, or CASH
        entry_price      = None     # Track entry price for stop loss
        entry_date       = None     # Track when we entered

        portfolio_values = []   # daily portfolio value
        trades           = []   # log of every trade made
        signals          = []   # log of every signal generated

        # ── 3. Loop through every trading day ─────────────────────
        
        # Track near-miss statistics for diagnostic
        system_near_misses = {i: [] for i in range(1, 8)}
        
        # Track system-level statistics
        system_stats = {
            i: {
                "fires": 0,
                "long_fires": 0,
                "short_fires": 0,
                "trades_contributed": 0,
                "name": f"System {i}"
            }
            for i in range(1, 8)
        }
        # Set proper names
        system_stats[1]["name"] = "Sys 1: Momentum Long"
        system_stats[2]["name"] = "Sys 2: Mean Rev Long #1"
        system_stats[3]["name"] = "Sys 3: Mean Rev Long #2"
        system_stats[4]["name"] = "Sys 4: Mean Rev Long #3"
        system_stats[5]["name"] = "Sys 5: Momentum Short #1"
        system_stats[6]["name"] = "Sys 6: Momentum Short #2"
        system_stats[7]["name"] = "Sys 7: Mean Rev Short"
        
        # Track evaluation counter for numbering
        evaluation_counter = 0
        
        # Convert start_date to timestamp for comparison
        eval_start = pd.Timestamp(start_date)
        
        for i, date in enumerate(common_dates):

            # Skip warm-up period - don't trade, just let indicators build
            if date < eval_start:
                continue

            # Get today's prices
            close_val = tqqq_df.loc[date, "Close"]
            if isinstance(close_val, pd.Series):
                tqqq_price = float(close_val.iloc[0])
            else:
                tqqq_price = float(close_val)
            close_val = sqqq_df.loc[date, "Close"]
            if isinstance(close_val, pd.Series):
                sqqq_price = float(close_val.iloc[0])
            else:
                sqqq_price = float(close_val)

            # Current portfolio value (cash + value of any shares held)
            if current_position == "TQQQ":
                portfolio_value = cash + (shares * tqqq_price)
            elif current_position == "SQQQ":
                portfolio_value = cash + (shares * sqqq_price)
            else:
                portfolio_value = cash

            # Generate signal from strategy
            signal_data = self.fetcher.get_signals_data_for_date(ndx_df, date, vix_df)
            if signal_data is None:
                portfolio_values.append({"date": date, "value": portfolio_value, "position": current_position})
                continue

            # Add portfolio_value, current_position, and date to signal_data for Whitelight strategy
            signal_data["portfolio_value"] = portfolio_value
            signal_data["current_position"] = current_position
            signal_data["date"] = date
            
            # Increment evaluation counter for tracking
            evaluation_counter += 1
            signal_data["evaluation_number"] = evaluation_counter
            
            # DIAGNOSTIC: Check how close System 1 gets to firing
            if hasattr(self.strategy, '_debug_get_system_conditions'):
                conditions = self.strategy._debug_get_system_conditions(signal_data)
                for sys_id, cond_met in conditions.items():
                    system_near_misses[sys_id].append(cond_met)
            
            # Get the strategy's signal (entry signal if in CASH, else we'll check exits)
            entry_signal = self.strategy.generate_signal(signal_data)
            
            # Track which systems fired (for statistics)
            if hasattr(self.strategy, 'get_last_fired_systems'):
                fired_systems = self.strategy.get_last_fired_systems()
                for sys_id in fired_systems:
                    if sys_id in system_stats:
                        system_stats[sys_id]["fires"] += 1
                        if entry_signal == "TQQQ":
                            system_stats[sys_id]["long_fires"] += 1
                        elif entry_signal == "SQQQ":
                            system_stats[sys_id]["short_fires"] += 1

            signals.append({
                "date":     date,
                "signal":   entry_signal,
                "qqq_price": signal_data.get("qqq_price", 0.0),
                "vix":      signal_data.get("vix", 20.0)
            })

            # ── 4. CHECK EXIT CONDITIONS FIRST ────────────────────
            should_exit = False
            exit_reason = ""
            
            if current_position == "TQQQ":
                # Exit TQQQ if:
                # 1. Strategy flips to SQQQ
                # 2. Trend breaks (NDX drops > 5% below MA20) - relaxed to prevent whipsaw
                # 3. Stop loss hit (-10%)
                current_price = tqqq_price
                stop_loss_pct = ((current_price / entry_price) - 1) if entry_price else 0.0
                trend_broken = signal_data.get("ndx_vs_ma20_pct", 0.0) < -5.0  # Relaxed from -1.0
                flip_to_sqqq = entry_signal == "SQQQ"
                stop_loss_hit = stop_loss_pct < -0.10
                
                if flip_to_sqqq:
                    should_exit = True
                    exit_reason = "Strategy flipped to SQQQ"
                elif trend_broken:
                    should_exit = True
                    exit_reason = f"Trend broken (NDX {signal_data['ndx_vs_ma20_pct']:.2f}% below MA20)"
                elif stop_loss_hit:
                    should_exit = True
                    exit_reason = f"Stop loss hit ({stop_loss_pct:.1%})"
                    
            elif current_position == "SQQQ":
                # Exit SQQQ if:
                # 1. Strategy flips to TQQQ
                # 2. Bear trend over (NDX crosses back above MA250)
                # 3. Stop loss hit (-10%)
                # 4. MAX HOLD DAYS exceeded (System 5: 15 days, System 6: 10 days)
                current_price = sqqq_price
                stop_loss_pct = ((current_price / entry_price) - 1) if entry_price else 0.0
                trend_reversed = signal_data.get("ndx_vs_ma250_pct", 0.0) > 0
                flip_to_tqqq = entry_signal == "TQQQ"
                stop_loss_hit = stop_loss_pct < -0.10
                
                # Check max hold days (CRITICAL for SQQQ decay prevention)
                days_held = (date - entry_date).days if entry_date else 0
                max_hold_exceeded = False
                max_hold_limit = None
                
                # Get the systems that triggered this trade
                if trades:
                    last_entry = [t for t in trades if t["action"] == "ENTRY"]
                    if last_entry:
                        entry_systems = last_entry[-1].get("systems_fired", [])
                        # Determine max hold based on which system fired
                        if 5 in entry_systems:
                            max_hold_limit = config.SYSTEM5_MAX_HOLD_DAYS
                        elif 6 in entry_systems:
                            max_hold_limit = config.SYSTEM6_MAX_HOLD_DAYS
                        
                        if max_hold_limit and days_held >= max_hold_limit:
                            max_hold_exceeded = True
                
                if flip_to_tqqq:
                    should_exit = True
                    exit_reason = "Strategy flipped to TQQQ"
                elif max_hold_exceeded:
                    should_exit = True
                    exit_reason = f"Max hold days exceeded ({days_held} days >= {max_hold_limit} day limit)"
                elif trend_reversed:
                    should_exit = True
                    exit_reason = f"Bear trend over (NDX {signal_data['ndx_vs_ma250_pct']:.2f}% above MA250)"
                elif stop_loss_hit:
                    should_exit = True
                    exit_reason = f"Stop loss hit ({stop_loss_pct:.1%})"
            
            # ── 5. EXECUTE EXIT IF NEEDED ─────────────────────────
            if should_exit:
                trade = self._execute_exit(
                    current_position, cash, shares, 
                    tqqq_price, sqqq_price, portfolio_value, date, exit_reason
                )
                cash = trade["cash_after"]
                shares = 0.0
                current_position = "CASH"
                entry_price = None
                entry_date = None
                trades.append(trade)
                
                # Simple exit message
                print(f"  [{date.date()}] EXIT → CASH  |  Portfolio: ${trade['cash_after']:,.2f}")

            # ── 6. CHECK ENTRY ONLY IF IN CASH ────────────────────
            if current_position == "CASH" and entry_signal != "CASH":
                # Get net_pct from position sizer BEFORE executing entry
                net_pct = 1.0  # fallback: deploy 100%
                if hasattr(self.strategy, 'get_last_decision'):
                    decision = self.strategy.get_last_decision()
                    net_pct = decision.get('net_pct', 1.0)
                    cash_pct = decision.get('cash_pct', 0.0)
                
                trade = self._execute_entry(
                    entry_signal, cash, shares,
                    tqqq_price, sqqq_price, portfolio_value, date,
                    net_pct=net_pct  # ← pass target allocation
                )
                
                # Track which systems contributed to this trade
                fired_systems_list = []
                if hasattr(self.strategy, 'get_last_fired_systems'):
                    fired_systems = self.strategy.get_last_fired_systems()
                    fired_systems_list = list(fired_systems)
                    for sys_id in fired_systems:
                        if sys_id in system_stats:
                            system_stats[sys_id]["trades_contributed"] += 1
                
                # Store fired systems in trade record
                trade["systems_fired"] = fired_systems_list
                
                # Store position allocation percentages (now matches actual execution)
                if entry_signal == "TQQQ":
                    trade["tqqq_pct"] = net_pct
                    trade["sqqq_pct"] = 0.0
                    trade["cash_pct"] = 1.0 - net_pct
                elif entry_signal == "SQQQ":
                    trade["tqqq_pct"] = 0.0
                    trade["sqqq_pct"] = net_pct
                    trade["cash_pct"] = 1.0 - net_pct
                else:
                    trade["tqqq_pct"] = 0.0
                    trade["sqqq_pct"] = 0.0
                    trade["cash_pct"] = 1.0
                
                cash = trade["cash_after"]
                shares = trade["shares_after"]
                current_position = entry_signal
                entry_price = trade["entry_price"]
                entry_date = date
                trades.append(trade)
                
                # Simple entry message with systems
                systems_str = ",".join([str(s) for s in fired_systems_list]) if fired_systems_list else "?"
                print(f"  [{date.date()}] ENTER {entry_signal}  |  Portfolio: ${portfolio_value:,.2f}  |  Systems: [{systems_str}]")

            # Recalculate portfolio value after potential trade
            if current_position == "TQQQ":
                portfolio_value = cash + (shares * tqqq_price)
            elif current_position == "SQQQ":
                portfolio_value = cash + (shares * sqqq_price)
            else:
                portfolio_value = cash

            portfolio_values.append({
                "date":     date,
                "value":    portfolio_value,
                "position": current_position
            })

        # ── 5. Also run buy-and-hold NDX benchmark ────────────────
        # Only include evaluation period dates (not warm-up period)
        eval_dates = [d for d in common_dates if d >= eval_start]
        benchmark = self._run_benchmark(ndx_df, eval_dates, eval_start)

        print(f"\n[Engine] Backtest complete. {len(trades)} trades executed.")

        return {
            "strategy_name":    self.strategy.get_name(),
            "start_date":       start_date,
            "end_date":         end_date,
            "starting_capital": self.starting_capital,
            "portfolio_values": pd.DataFrame(portfolio_values).set_index("date"),
            "trades":           pd.DataFrame(trades) if trades else pd.DataFrame(),
            "signals":          pd.DataFrame(signals).set_index("date"),
            "benchmark":        benchmark,
            "system_stats":     system_stats,  # Add system stats to results
            "total_days":       len(common_dates),
        }

    def _execute_entry(self, signal, cash, shares,
                       tqqq_price, sqqq_price, portfolio_value, date,
                       net_pct: float = 1.0) -> dict:
        """
        Execute entry into TQQQ or SQQQ position with target allocation.
        
        Uses rebalancing logic:
          portfolio_value = cash + position_value
          target_value = portfolio_value * net_pct
          current_value = shares * price
          difference = target_value - current_value
        
        Args:
            net_pct: target allocation percentage (e.g., 0.40 = 40% of portfolio)
        """
        if signal == "TQQQ":
            price = tqqq_price
            buy_price = tqqq_price * (1 + self.SLIPPAGE)
        elif signal == "SQQQ":
            price = sqqq_price
            buy_price = sqqq_price * (1 + self.SLIPPAGE)
        else:
            return {
                "date":         date,
                "action":       "ENTRY",
                "from":         "CASH",
                "to":           signal,
                "shares":       0.0,
                "price":        0.0,
                "entry_price":  0.0,
                "cash_after":   cash,
                "shares_after": 0.0,
                "value":        portfolio_value
            }
        
        # Use the portfolio_value parameter (correctly calculated before entry)
        # This is the TRUE portfolio value we should allocate from
        # DO NOT recalculate here or we get geometric decay!
        
        # Calculate target allocation
        target_value = portfolio_value * net_pct
        current_value = shares * price
        difference = target_value - current_value
        
        # Safety check: don't buy more than we have in cash
        shares_to_buy = difference / buy_price
        cost = shares_to_buy * buy_price
        
        if cost > cash:
            # Cap at available cash
            cost = cash
            shares_to_buy = cash / buy_price
        
        # Update cash and shares
        cash = cash - cost
        shares = shares + shares_to_buy
        entry_price = buy_price  # Use actual buy price (with slippage) for stop loss calculations
        
        return {
            "date":         date,
            "action":       "ENTRY",
            "from":         "CASH",
            "to":           signal,
            "shares":       shares,
            "price":        entry_price,
            "entry_price":  entry_price,
            "cash_after":   cash,
            "shares_after": shares,
            "value":        portfolio_value
        }

    def _execute_exit(self, position, cash, shares,
                      tqqq_price, sqqq_price, portfolio_value, date, reason) -> dict:
        """
        Execute exit from TQQQ or SQQQ back to CASH.
        """
        if position == "TQQQ":
            sell_price = tqqq_price * (1 - self.SLIPPAGE)
            cash = cash + (shares * sell_price)  # ADD to existing cash, don't overwrite!
            exit_price = tqqq_price
        elif position == "SQQQ":
            sell_price = sqqq_price * (1 - self.SLIPPAGE)
            cash = cash + (shares * sell_price)  # ADD to existing cash, don't overwrite!
            exit_price = sqqq_price
        else:
            exit_price = 0.0
        
        return {
            "date":         date,
            "action":       "EXIT",
            "from":         position,
            "to":           "CASH",
            "shares":       0.0,
            "price":        exit_price,
            "exit_price":   exit_price,
            "reason":       reason,
            "cash_after":   cash,
            "shares_after": 0.0,
            "value":        portfolio_value
        }

    def _execute_trade(self, new_signal, prev_signal, current_position,
                       cash, shares, tqqq_price, sqqq_price,
                       portfolio_value, date) -> dict:
        """
        DEPRECATED: Old method kept for compatibility.
        Simulates selling current position and buying new one.
        Applies slippage cost on each trade.
        """
        # Step 1: Sell current position
        if current_position == "TQQQ":
            sell_price = tqqq_price * (1 - self.SLIPPAGE)
            cash = shares * sell_price
            shares = 0.0
        elif current_position == "SQQQ":
            sell_price = sqqq_price * (1 - self.SLIPPAGE)
            cash = shares * sell_price
            shares = 0.0

        # Step 2: Buy new position
        if new_signal == "TQQQ":
            buy_price = tqqq_price * (1 + self.SLIPPAGE)
            shares = cash / buy_price
            cash = 0.0
            symbol_price = tqqq_price
        elif new_signal == "SQQQ":
            buy_price = sqqq_price * (1 + self.SLIPPAGE)
            shares = cash / buy_price
            cash = 0.0
            symbol_price = sqqq_price
        else:
            # CASH — just sold, don't buy anything
            symbol_price = 0.0

        return {
            "date":         date,
            "from":         prev_signal,
            "to":           new_signal,
            "shares":       shares,
            "price":        symbol_price,
            "cash_after":   cash,
            "shares_after": shares,
            "value":        portfolio_value
        }

    def _run_benchmark(self, ndx_df: pd.DataFrame, dates, eval_start) -> pd.DataFrame:
        """
        Simulates buying and holding NDX from the evaluation start date.
        Uses the first day of the evaluation period as entry point.
        """
        ndx_close = ndx_df.loc[dates, "Close"]
        initial_val = ndx_close.iloc[0]  # First day of evaluation period
        if isinstance(initial_val, pd.Series):
            initial_price = float(initial_val.iloc[0])
        else:
            initial_price = float(initial_val)
        shares = self.starting_capital / initial_price

        benchmark_values = []
        for date in dates:
            price_val = ndx_close.loc[date]
            if isinstance(price_val, pd.Series):
                price = float(price_val.iloc[0])
            else:
                price = float(price_val)
            benchmark_values.append({
                "date":  date,
                "value": shares * price
            })

        return pd.DataFrame(benchmark_values).set_index("date")
    
    def _print_trade_log(self, trades: list, starting_capital: float, final_value: float):
        """Print a detailed log of all trades with P&L breakdown."""
        print("\n" + "="*80)
        print("  📋 DETAILED TRADE LOG")
        print("="*80)
        
        # Separate entries and exits
        entries = [t for t in trades if t["action"] == "ENTRY"]
        exits = [t for t in trades if t["action"] == "EXIT"]
        
        print(f"\nTotal Trades: {len(trades)} ({len(entries)} entries, {len(exits)} exits)")
        print(f"Starting Capital: ${starting_capital:,.2f}")
        print(f"Final Portfolio:  ${final_value:,.2f}")
        print(f"Net P&L:          ${final_value - starting_capital:+,.2f} ({(final_value/starting_capital - 1)*100:+.1f}%)\n")
        
        # Track round trips for statistics
        wins = 0
        losses = 0
        total_gain = 0.0
        total_loss = 0.0
        
        print("-" * 80)
        
        # Show each complete round trip (entry + exit pair)
        for i in range(min(len(entries), len(exits))):
            entry = entries[i]
            exit_trade = exits[i]
            
            # Calculate P&L for this trade
            entry_value = entry["value"]
            exit_value = exit_trade["value"]
            pnl = exit_value - entry_value
            pnl_pct = (pnl / entry_value) * 100
            
            # Calculate holding period
            holding_days = (exit_trade["date"] - entry["date"]).days
            
            # Track wins/losses
            if pnl > 0:
                wins += 1
                total_gain += pnl
                result = "✅ WIN "
            else:
                losses += 1
                total_loss += abs(pnl)
                result = "❌ LOSS"
            
            print(f"\n{result} Trade #{i+1}")
            print(f"  Entry:  {entry['date'].strftime('%Y-%m-%d')} → {entry['to']:4s} @ ${entry['price']:.2f}")
            print(f"          Portfolio: ${entry_value:,.2f}")
            print(f"  Exit:   {exit_trade['date'].strftime('%Y-%m-%d')} → CASH @ ${exit_trade['exit_price']:.2f}")
            print(f"          Portfolio: ${exit_value:,.2f}")
            print(f"          Reason: {exit_trade['reason']}")
            print(f"  P&L:    ${pnl:+,.2f} ({pnl_pct:+.2f}%)")
            print(f"  Hold:   {holding_days} days")
            print("-" * 80)
        
        # Show any open position at end of backtest
        if len(entries) > len(exits):
            print(f"\n⚠️  OPEN POSITION AT END OF PERIOD:")
            last_entry = entries[-1]
            print(f"  Entry Date: {last_entry['date'].strftime('%Y-%m-%d')}")
            print(f"  Position:   {last_entry['to']} @ ${last_entry['price']:.2f}")
            print(f"  Shares:     {last_entry['shares_after']:.2f}")
            print(f"  Entry Portfolio: ${last_entry['value']:,.2f}")
            print(f"  Final Portfolio: ${final_value:,.2f}")
            
            # Calculate unrealized P&L
            unrealized_pnl = final_value - last_entry['value']
            unrealized_pct = (unrealized_pnl / last_entry['value']) * 100
            print(f"  Unrealized P&L: ${unrealized_pnl:+,.2f} ({unrealized_pct:+.2f}%)")
            print("-" * 80)
        
        # Summary statistics
        total_closed_trades = wins + losses
        if total_closed_trades > 0:
            print(f"\n📊 CLOSED TRADES SUMMARY:")
            print(f"  Win Rate:      {wins}/{total_closed_trades} ({wins/total_closed_trades*100:.1f}%)")
            print(f"  Total Gains:   ${total_gain:+,.2f}")
            print(f"  Total Losses:  ${-total_loss:,.2f}")
            
            if total_loss > 0:
                profit_factor = total_gain / total_loss
                print(f"  Profit Factor: {profit_factor:.2f}")
            
            if wins > 0:
                avg_win = total_gain / wins
                print(f"  Avg Win:       ${avg_win:,.2f}")
            
            if losses > 0:
                avg_loss = total_loss / losses
                print(f"  Avg Loss:      ${avg_loss:,.2f}")
        
        print("=" * 80 + "\n")
    
    def _print_compact_trade_table(self, trades_df: pd.DataFrame, starting_capital: float, final_portfolio_value: float = None, end_date: str = None):
        """Print a simple, clear trade table showing only essential information."""
        if trades_df.empty:
            return
        
        # Filter to only entry/exit pairs
        entries = trades_df[trades_df["action"] == "ENTRY"].reset_index(drop=True)
        exits = trades_df[trades_df["action"] == "EXIT"].reset_index(drop=True)
        
        print("\n" + "=" * 150)
        print("TRADE SUMMARY")
        print("=" * 150)
        print(f"{'#':<4} {'Entry Date':<12} {'Exit Date':<12} {'Asset':<6} {'Days':<6} "
              f"{'P&L %':<10} {'Portfolio $':<15} {'% TQQQ':<8} {'% SQQQ':<8} {'% CASH':<8} {'Systems':<15}")
        print("-" * 150)
        
        # Print all completed trades (entry + exit pairs)
        for i in range(min(len(entries), len(exits))):
            entry = entries.iloc[i]
            exit_trade = exits.iloc[i]
            
            entry_date = pd.to_datetime(entry["date"]).strftime("%Y-%m-%d")
            exit_date = pd.to_datetime(exit_trade["date"]).strftime("%Y-%m-%d")
            direction = entry["to"]
            
            # Calculate days held
            days = (pd.to_datetime(exit_trade["date"]) - pd.to_datetime(entry["date"])).days
            
            # Calculate P&L percentage only
            entry_value = entry["value"]
            exit_value = exit_trade["value"]
            pnl_pct = ((exit_value / entry_value) - 1) * 100 if entry_value > 0 else 0
            
            # Get position allocation percentages
            tqqq_pct = entry.get("tqqq_pct", 0.0) * 100
            sqqq_pct = entry.get("sqqq_pct", 0.0) * 100
            cash_pct = entry.get("cash_pct", 0.0) * 100
            
            # Get systems that fired for this trade
            systems = entry.get("systems_fired", [])
            systems_str = ",".join([str(s) for s in systems]) if systems else "-"
            
            # Result indicator
            result = "✅" if pnl_pct >= 0 else "❌"
            
            print(f"{result} {i+1:<2} {entry_date:<12} {exit_date:<12} {direction:<6} {days:<6} "
                  f"{pnl_pct:>+9.2f}% ${exit_value:>14,.2f} {tqqq_pct:>6.1f}% {sqqq_pct:>6.1f}% {cash_pct:>6.1f}% [{systems_str:<13}]")
        
        # Check for open position (entry without exit)
        if len(entries) > len(exits):
            print("-" * 150)
            print("OPEN POSITION")
            print("-" * 150)
            
            open_entry = entries.iloc[len(exits)]
            entry_date = pd.to_datetime(open_entry["date"]).strftime("%Y-%m-%d")
            direction = open_entry["to"]
            entry_value = open_entry["value"]
            
            # Use final portfolio value passed from results
            current_portfolio = final_portfolio_value if final_portfolio_value is not None else entry_value
            
            # P&L percentage
            pnl_pct = ((current_portfolio / entry_value) - 1) * 100 if entry_value > 0 else 0
            
            # Days held (from entry to end of backtest)
            if end_date:
                end_date_dt = pd.to_datetime(end_date)
            else:
                end_date_dt = pd.to_datetime(trades_df.iloc[-1]["date"])
            
            entry_date_dt = pd.to_datetime(open_entry["date"])
            days_held = (end_date_dt - entry_date_dt).days
            
            # Format the end date string
            end_date_str = end_date_dt.strftime("%Y-%m-%d")
            
            # Get position allocation percentages
            tqqq_pct = open_entry.get("tqqq_pct", 0.0) * 100
            sqqq_pct = open_entry.get("sqqq_pct", 0.0) * 100
            cash_pct = open_entry.get("cash_pct", 0.0) * 100
            
            # Get systems
            systems = open_entry.get("systems_fired", [])
            systems_str = ",".join([str(s) for s in systems]) if systems else "-"
            
            result = "📊"
            print(f"{result} {len(exits)+1:<2} {entry_date:<12} {end_date_str:<12} {direction:<6} {days_held:<6} "
                  f"{pnl_pct:>+9.2f}% ${current_portfolio:>14,.2f} {tqqq_pct:>6.1f}% {sqqq_pct:>6.1f}% {cash_pct:>6.1f}% [{systems_str:<13}] ← HOLDING")
        
        print("=" * 150)
        print(f"Total: {len(entries)} trades ({len(exits)} closed, {len(entries)-len(exits)} open)")
        print("=" * 150 + "\n")
    
    def _print_system_summary(self, system_stats: dict, total_days: int):
        """Print a summary table showing performance of each system."""
        print("\n" + "=" * 80)
        print("SYSTEM PERFORMANCE SUMMARY")
        print("=" * 80)
        print(f"{'System':<25} {'Fires':<8} {'Long':<8} {'Short':<8} {'Trades':<8} {'Fire %':<8}")
        print("-" * 80)
        
        total_fires = 0
        total_trades = 0
        
        for sys_id in range(1, 8):
            stats = system_stats[sys_id]
            fires = stats["fires"]
            long_fires = stats["long_fires"]
            short_fires = stats["short_fires"]
            trades = stats["trades_contributed"]
            fire_pct = (fires / total_days * 100) if total_days > 0 else 0.0
            
            total_fires += fires
            total_trades += trades
            
            print(f"{stats['name']:<25} {fires:<8} {long_fires:<8} {short_fires:<8} {trades:<8} {fire_pct:<7.1f}%")
        
        print("-" * 80)
        print(f"{'TOTAL':<25} {total_fires:<8} {'':<8} {'':<8} {total_trades:<8}")
        print("=" * 80)
        print(f"Note: 'Fires' = days system met its conditions")
        print(f"      'Trades' = actual entries contributed to (multiple systems can fire simultaneously)")
        print("=" * 80 + "\n")
    
    def _print_near_miss_diagnostic(self, system_near_misses: dict):
        """Print diagnostic showing how close each system got to firing."""
        print("\n" + "="*70)
        print("NEAR-MISS DIAGNOSTIC: How close did systems get to firing?")
        print("="*70)
        
        for sys_id in [1, 2]:  # Focus on Systems 1 and 2
            conditions = system_near_misses[sys_id]
            if not conditions:
                continue
            
            total = 4  # Now 4 conditions for both (BB removed)
            max_met = max(conditions)
            fired_count = sum(1 for c in conditions if c == total)
            
            print(f"\nSystem {sys_id} ({total} conditions required):")
            print(f"  Fired: {fired_count} times out of {len(conditions)} days")
            print(f"  Best: {max_met}/{total} conditions met simultaneously")
            
            # Distribution
            distribution = {}
            for count in conditions:
                distribution[count] = distribution.get(count, 0) + 1
            
            print(f"  Distribution:")
            for count in sorted(distribution.keys(), reverse=True):
                pct = (distribution[count] / len(conditions)) * 100
                bar = "█" * min(int(pct / 2), 40)
                print(f"    {count}/{total}: {distribution[count]:4d} days ({pct:5.1f}%) {bar}")
        
        print("\n" + "="*70)
        print("INTERPRETATION:")
        if system_near_misses[1]:
            max_sys1 = max(system_near_misses[1])
            if max_sys1 >= 3:
                print("✓ System 1 gets 3-4/4 conditions → ONE condition is blocking")
            elif max_sys1 >= 2:
                print("⚠ System 1 gets 2/4 conditions → 2 thresholds need adjustment")
            else:
                print("✗ System 1 only gets 0-1/4 → Strategy design doesn't match market")
        print("="*70 + "\n")