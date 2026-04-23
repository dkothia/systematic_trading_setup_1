import os
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetAssetsRequest
from alpaca.trading.enums import AssetClass
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestQuoteRequest

load_dotenv()


class AlpacaClient:
    """
    Manages the connection to Alpaca.
    Handles authentication, account info, and market data.

    Switching between paper and live trading is one setting in .env:
        ALPACA_PAPER=true  → paper trading (fake money, safe to test)
        ALPACA_PAPER=false → live trading  (real money)
    """

    def __init__(self):
        self.api_key    = os.getenv("ALPACA_API_KEY")
        self.secret_key = os.getenv("ALPACA_SECRET_KEY")
        self.paper      = os.getenv("ALPACA_PAPER", "true").lower() == "true"

        if not self.api_key or not self.secret_key:
            raise ValueError(
                "[AlpacaClient] Missing API keys. "
                "Make sure ALPACA_API_KEY and ALPACA_SECRET_KEY are set in your .env file."
            )

        # Trading client — for placing orders, checking positions, account info
        self.trading = TradingClient(
            api_key=self.api_key,
            secret_key=self.secret_key,
            paper=self.paper
        )

        # Market data client — for fetching prices
        self.market_data = StockHistoricalDataClient(
            api_key=self.api_key,
            secret_key=self.secret_key
        )

        mode = "PAPER" if self.paper else "LIVE ⚠️"
        print(f"[AlpacaClient] Connected in {mode} mode")

    # ─────────────────────────────────────────
    # ACCOUNT INFO
    # ─────────────────────────────────────────

    def get_account(self) -> dict:
        """
        Returns full account details from Alpaca.
        Includes equity, buying power, cash, status.
        """
        account = self.trading.get_account()
        return account

    def get_portfolio_value(self) -> float:
        """
        Total current value of the portfolio (cash + open positions).
        This is the number used for position sizing.
        """
        account = self.trading.get_account()
        value   = float(account.equity)
        print(f"[AlpacaClient] Portfolio value: ${value:,.2f}")
        return value

    def get_cash(self) -> float:
        """How much uninvested cash is sitting in the account."""
        account = self.trading.get_account()
        cash    = float(account.cash)
        print(f"[AlpacaClient] Cash available: ${cash:,.2f}")
        return cash

    def get_buying_power(self) -> float:
        """How much you can spend on the next trade."""
        account = self.trading.get_account()
        return float(account.buying_power)

    def is_account_active(self) -> bool:
        """Returns True if account is in good standing and can trade."""
        account = self.trading.get_account()
        active  = account.status == "ACTIVE"
        if not active:
            print(f"[AlpacaClient] ⚠️ Account status: {account.status}")
        return active

    def print_account_summary(self):
        """Prints a clean summary of your account to the terminal."""
        account = self.trading.get_account()
        mode    = "PAPER" if self.paper else "LIVE"

        print(f"\n[AlpacaClient] ── Account Summary ({mode}) ──")
        print(f"  Status        : {account.status}")
        print(f"  Equity        : ${float(account.equity):>12,.2f}")
        print(f"  Cash          : ${float(account.cash):>12,.2f}")
        print(f"  Buying Power  : ${float(account.buying_power):>12,.2f}")
        print(f"  Portfolio Val : ${float(account.portfolio_value):>12,.2f}")
        print(f"  Day Trade PDT : {account.pattern_day_trader}")
        print(f"  Trading Block : {account.trading_blocked}")
        print(f"─────────────────────────────────────────\n")

    # ─────────────────────────────────────────
    # POSITIONS
    # ─────────────────────────────────────────

    def get_all_positions(self) -> list:
        """
        Returns list of all currently open positions.
        Each position has: symbol, qty, market_value, avg_entry_price, unrealized_pl
        """
        positions = self.trading.get_all_positions()
        return positions

    def get_position(self, symbol: str):
        """
        Get details for a specific position.
        Returns None if you don't hold that symbol.
        """
        try:
            position = self.trading.get_open_position(symbol)
            return position
        except Exception:
            return None

    def get_current_holding(self) -> str:
        """
        Returns what you're currently holding: "TQQQ", "SQQQ", or "CASH".
        This is the key question asked before every trade decision.
        """
        positions = self.get_all_positions()

        if not positions:
            return "CASH"

        # Find if we hold TQQQ or SQQQ
        for pos in positions:
            if pos.symbol in ["TQQQ", "SQQQ"]:
                qty = float(pos.qty)
                if qty > 0:
                    print(f"[AlpacaClient] Currently holding: {pos.symbol} "
                          f"({qty} shares @ ${float(pos.avg_entry_price):.2f})")
                    return pos.symbol

        return "CASH"

    def get_position_value(self, symbol: str) -> float:
        """Current market value of a position in dollars."""
        position = self.get_position(symbol)
        if position is None:
            return 0.0
        return float(position.market_value)

    def get_unrealized_pnl(self, symbol: str) -> float:
        """Unrealized profit/loss on a position in dollars."""
        position = self.get_position(symbol)
        if position is None:
            return 0.0
        return float(position.unrealized_pl)

    # ─────────────────────────────────────────
    # MARKET DATA
    # ─────────────────────────────────────────

    def get_latest_price(self, symbol: str) -> float:
        """
        Fetch the latest ask price for a symbol.
        Used right before placing an order.
        """
        try:
            request = StockLatestQuoteRequest(symbol_or_symbols=symbol)
            quote   = self.market_data.get_stock_latest_quote(request)
            price   = float(quote[symbol].ask_price)
            print(f"[AlpacaClient] {symbol} latest price: ${price:.2f}")
            return price
        except Exception as e:
            print(f"[AlpacaClient] Failed to get price for {symbol}: {e}")
            return 0.0

    def get_market_status(self) -> dict:
        """
        Is the market open right now?
        Returns dict with is_open, next_open, next_close.
        """
        clock = self.trading.get_clock()
        status = {
            "is_open":    clock.is_open,
            "next_open":  str(clock.next_open),
            "next_close": str(clock.next_close),
            "timestamp":  str(clock.timestamp)
        }
        print(f"[AlpacaClient] Market open: {status['is_open']}")
        return status

    def is_market_open(self) -> bool:
        """Simple check — is the market open right now?"""
        return self.trading.get_clock().is_open

    # ─────────────────────────────────────────
    # ORDERS
    # ─────────────────────────────────────────

    def get_open_orders(self) -> list:
        """Returns all pending/unfilled orders."""
        from alpaca.trading.requests import GetOrdersRequest
        from alpaca.trading.enums import QueryOrderStatus
        request = GetOrdersRequest(status=QueryOrderStatus.OPEN)
        return self.trading.get_orders(filter=request)

    def cancel_all_orders(self):
        """Cancel every pending order. Called before placing new trades."""
        try:
            self.trading.cancel_orders()
            print("[AlpacaClient] All pending orders cancelled.")
        except Exception as e:
            print(f"[AlpacaClient] Error cancelling orders: {e}")