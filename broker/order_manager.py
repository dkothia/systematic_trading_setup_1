import time
from alpaca.trading.requests import MarketOrderRequest, ClosePositionRequest
from alpaca.trading.enums import OrderSide, TimeInForce

from .alpaca_client import AlpacaClient
from risk.position_sizer import PositionSizer


class OrderManager:
    """
    Executes trades based on signals from strategies.

    This is the only place in the entire codebase that places real orders.
    Everything else just produces signals — this file acts on them.

    Trade flow for every signal:
      1. Check circuit breaker (if tripped → do nothing)
      2. Check if signal is different from current holding
      3. Cancel any pending orders
      4. Close current position
      5. Wait for fill confirmation
      6. Calculate new position size
      7. Open new position
      8. Confirm fill
    """

    ORDER_FILL_TIMEOUT = 30   # seconds to wait for an order to fill
    ORDER_POLL_INTERVAL = 2   # seconds between fill checks

    def __init__(self, alpaca_client: AlpacaClient, position_sizer: PositionSizer):
        self.client = alpaca_client
        self.sizer  = position_sizer

    # ─────────────────────────────────────────
    # MAIN ENTRY POINT
    # ─────────────────────────────────────────

    def execute_signal(self, signal: str, confidence: float = 0.5) -> dict:
        """
        Core method. Called once per day with today's signal.
        Handles the full trade rotation from current position → new position.

        Args:
            signal:     "TQQQ", "SQQQ", or "CASH"
            confidence: strategy confidence score (0.0–1.0) for position sizing

        Returns:
            dict with trade result details
        """
        print(f"\n[OrderManager] ══════════════════════════════")
        print(f"[OrderManager] Signal received: {signal}")
        print(f"[OrderManager] Confidence:      {confidence:.2f}")

        # ── Safety checks ─────────────────────────────────────────
        if not self.client.is_account_active():
            return self._result("SKIPPED", "Account not active")

        if not self.client.is_market_open():
            return self._result("SKIPPED", "Market is closed")

        portfolio_value = self.client.get_portfolio_value()

        # Check circuit breaker
        if self.sizer.check_circuit_breaker(portfolio_value):
            return self._result("SKIPPED", "Circuit breaker active — trading halted")

        # ── Check current position ────────────────────────────────
        current_holding = self.client.get_current_holding()
        print(f"[OrderManager] Currently holding: {current_holding}")

        if signal == current_holding:
            print(f"[OrderManager] Already in {signal}. No trade needed.")
            return self._result("NO_TRADE", f"Already holding {signal}")

        # ── Cancel any pending orders ─────────────────────────────
        self.client.cancel_all_orders()

        # ── Step 1: Close current position ───────────────────────
        if current_holding != "CASH":
            close_result = self._close_position(current_holding)
            if not close_result["success"]:
                return self._result("FAILED", f"Could not close {current_holding}")

        # ── Step 2: Open new position ─────────────────────────────
        if signal == "CASH":
            print(f"[OrderManager] Signal is CASH — staying in cash, no new position.")
            return self._result("SUCCESS", "Moved to CASH", from_pos=current_holding, to_pos="CASH")

        open_result = self._open_position(signal, portfolio_value, confidence)
        if not open_result["success"]:
            return self._result("FAILED", f"Could not open {signal}")

        print(f"[OrderManager] ✅ Trade complete: {current_holding} → {signal}")
        print(f"[OrderManager] ══════════════════════════════\n")

        return self._result(
            status="SUCCESS",
            message=f"Rotated {current_holding} → {signal}",
            from_pos=current_holding,
            to_pos=signal,
            shares=open_result.get("shares"),
            price=open_result.get("price"),
            dollar_amount=open_result.get("dollar_amount")
        )

    # ─────────────────────────────────────────
    # OPEN / CLOSE
    # ─────────────────────────────────────────

    def _close_position(self, symbol: str) -> dict:
        """
        Close the entire position in a symbol.
        Waits for confirmation before returning.
        """
        print(f"[OrderManager] Closing position: {symbol}...")

        try:
            self.client.trading.close_position(symbol)
            filled = self._wait_for_position_closed(symbol)

            if filled:
                print(f"[OrderManager] ✅ {symbol} position closed.")
                return {"success": True}
            else:
                print(f"[OrderManager] ⚠️ {symbol} close order timed out — check manually.")
                return {"success": False}

        except Exception as e:
            print(f"[OrderManager] ❌ Error closing {symbol}: {e}")
            return {"success": False}

    def _open_position(self, symbol: str, portfolio_value: float, confidence: float) -> dict:
        """
        Calculate position size and place a market buy order.
        Waits for fill confirmation before returning.
        """
        # Refresh portfolio value after closing old position
        portfolio_value = self.client.get_portfolio_value()
        vix = self._get_vix_safely()

        # Calculate how many dollars to invest
        dollar_amount = self.sizer.get_position_size(portfolio_value, vix, confidence)

        if dollar_amount <= 0:
            print(f"[OrderManager] Position size is $0. Skipping buy.")
            return {"success": False}

        # Get current price and convert to shares
        price  = self.client.get_latest_price(symbol)
        shares = self.sizer.get_share_count(dollar_amount, price)

        if shares <= 0:
            print(f"[OrderManager] Share count is 0 (not enough buying power). Skipping.")
            return {"success": False}

        print(f"[OrderManager] Buying {shares} shares of {symbol} "
              f"@ ~${price:.2f} = ~${shares * price:,.2f}")

        try:
            order_request = MarketOrderRequest(
                symbol=symbol,
                qty=shares,
                side=OrderSide.BUY,
                time_in_force=TimeInForce.DAY
            )
            order = self.client.trading.submit_order(order_request)
            print(f"[OrderManager] Order submitted. ID: {order.id}")

            # Wait for fill
            filled_order = self._wait_for_fill(order.id)

            if filled_order:
                filled_price = float(filled_order.filled_avg_price or price)
                print(f"[OrderManager] ✅ Filled {shares} {symbol} @ ${filled_price:.2f}")
                return {
                    "success":      True,
                    "shares":       shares,
                    "price":        filled_price,
                    "dollar_amount": shares * filled_price
                }
            else:
                print(f"[OrderManager] ⚠️ Order not filled within timeout. Check Alpaca dashboard.")
                return {"success": False}

        except Exception as e:
            print(f"[OrderManager] ❌ Error placing order for {symbol}: {e}")
            return {"success": False}

    # ─────────────────────────────────────────
    # STOP LOSS CHECK
    # ─────────────────────────────────────────

    def check_stop_loss(self, stop_loss_pct: float = 0.10) -> dict:
        """
        Check if any open position has hit the stop loss threshold.
        Call this at market open before running the main signal.

        Args:
            stop_loss_pct: close position if loss exceeds this % (default 10%)

        Returns:
            dict with action taken
        """
        positions = self.client.get_all_positions()

        for pos in positions:
            if pos.symbol not in ["TQQQ", "SQQQ"]:
                continue

            unrealized_pnl  = float(pos.unrealized_pl)
            market_value    = float(pos.market_value)
            cost_basis      = float(pos.cost_basis)
            loss_pct        = unrealized_pnl / cost_basis if cost_basis > 0 else 0

            print(f"[OrderManager] {pos.symbol}: P&L = ${unrealized_pnl:,.2f} ({loss_pct:.1%})")

            if loss_pct <= -stop_loss_pct:
                print(f"[OrderManager] 🚨 Stop loss triggered on {pos.symbol}! "
                      f"Loss: {loss_pct:.1%} exceeds -{stop_loss_pct:.0%}")
                result = self._close_position(pos.symbol)
                return {
                    "action":  "STOP_LOSS",
                    "symbol":  pos.symbol,
                    "loss_pct": loss_pct,
                    "closed":  result["success"]
                }

        return {"action": "NONE", "message": "No stop loss triggered"}

    def close_all_positions(self) -> bool:
        """
        Emergency: close everything immediately.
        Use when circuit breaker trips or you want to go fully to cash.
        """
        print("[OrderManager] 🚨 Closing ALL positions...")
        try:
            self.client.trading.close_all_positions(cancel_orders=True)
            print("[OrderManager] All positions closed.")
            return True
        except Exception as e:
            print(f"[OrderManager] Error closing all positions: {e}")
            return False

    # ─────────────────────────────────────────
    # ORDER FILL HELPERS
    # ─────────────────────────────────────────

    def _wait_for_fill(self, order_id: str):
        """
        Polls Alpaca until the order is filled or timeout is reached.
        Returns the filled order object, or None if timed out.
        """
        elapsed = 0
        while elapsed < self.ORDER_FILL_TIMEOUT:
            try:
                order = self.client.trading.get_order_by_id(order_id)
                if order.status == "filled":
                    return order
                if order.status in ["cancelled", "expired", "rejected"]:
                    print(f"[OrderManager] Order {order_id} ended with status: {order.status}")
                    return None
            except Exception as e:
                print(f"[OrderManager] Error polling order: {e}")

            time.sleep(self.ORDER_POLL_INTERVAL)
            elapsed += self.ORDER_POLL_INTERVAL
            print(f"[OrderManager] Waiting for fill... ({elapsed}s)")

        print(f"[OrderManager] Order fill timed out after {self.ORDER_FILL_TIMEOUT}s")
        return None

    def _wait_for_position_closed(self, symbol: str) -> bool:
        """
        Polls until the position in a symbol shows as closed.
        Returns True if closed, False if timed out.
        """
        elapsed = 0
        while elapsed < self.ORDER_FILL_TIMEOUT:
            position = self.client.get_position(symbol)
            if position is None:
                return True   # position no longer exists = closed

            time.sleep(self.ORDER_POLL_INTERVAL)
            elapsed += self.ORDER_POLL_INTERVAL
            print(f"[OrderManager] Waiting for {symbol} to close... ({elapsed}s)")

        return False

    # ─────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────

    def _get_vix_safely(self) -> float:
        """Fetch VIX, return safe default if it fails."""
        try:
            import yfinance as yf
            vix = yf.Ticker("^VIX").fast_info["last_price"]
            return float(vix)
        except Exception:
            print("[OrderManager] Could not fetch VIX. Using default: 20.0")
            return 20.0

    def _result(
        self,
        status:       str,
        message:      str,
        from_pos:     str = None,
        to_pos:       str = None,
        shares:       int = None,
        price:        float = None,
        dollar_amount: float = None
    ) -> dict:
        """Standardised result dict returned after every execute_signal() call."""
        result = {
            "status":       status,
            "message":      message,
            "from":         from_pos,
            "to":           to_pos,
            "shares":       shares,
            "price":        price,
            "dollar_amount": dollar_amount
        }
        print(f"[OrderManager] Result: {status} — {message}")
        return result