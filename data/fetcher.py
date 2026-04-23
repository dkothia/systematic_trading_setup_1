"""
data/fetcher.py

Responsible for TRADE EXECUTION data only:
  - TQQQ current price      (to calculate share count)
  - SQQQ current price      (to calculate share count)
  - VIX current value       (passed t            dist_ma250_pct = abs(ndx_vs_ma250_pct)
            
            # BB days above upper (count consecutive days) - using config values
            bb_upper_series_bool = ndx_hist['Close'] >= (ma20_series + config.BB_STD_DEV * bb_std_series)
            bb_days_above_upper = 0
            for val in reversed(bb_upper_series_bool.values[-20:]):  # Check last 20 days only
                if val:
                    bb_days_above_upper += 1
                else:
                    break
            
            # BB days below lower (count consecutive days) - using config values
            bb_lower_series_bool = ndx_hist['Close'] <= (ma20_series - config.BB_STD_DEV * bb_std_series)zer as overlay)
  - TQQQ/SQQQ history       (for backtesting P&L calculations)

NOT responsible for signal data.
Signal data (NDX, MA20, MA250, Bollinger Bands, ROC) lives in:
  → strategies/signals.py (NDXSignals class)

Why the split:
  Signals are based on ^NDX (the raw index).
  Trades are executed in TQQQ and SQQQ (the leveraged ETFs).
  These are different instruments and should be fetched separately.
  Mixing them was the original bug — QQQ ≠ NDX.

  QQQ  : ETF tracking NDX, has 0.20% fee drag, dividend adjustments
  ^NDX : The raw Nasdaq-100 index — no fee drag, no dividends
  TQQQ : 3x leveraged ETF tracking ^NDX directly (not QQQ)

  Using QQQ for signals introduces a small but real tracking error
  vs what TQQQ actually tracks.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import config


class DataFetcher:
    """
    Fetches TQQQ/SQQQ prices and VIX.
    Used by order_manager.py to calculate share counts and by the
    position sizer for the VIX overlay.
    """

    def __init__(self, alpaca_client=None):
        """
        alpaca_client: pass in for live/paper trading (faster, real-time)
        None:          uses yfinance only (backtesting / fallback)
        """
        self.alpaca = alpaca_client

    # ─────────────────────────────────────────
    # LIVE PRICES
    # ─────────────────────────────────────────

    def get_latest_price(self, symbol: str) -> float:
        """
        Get the current market price of a symbol.
        Uses Alpaca if connected, falls back to yfinance.

        Args:
            symbol: "TQQQ" or "SQQQ"

        Returns:
            current price as float
        """
        if self.alpaca:
            try:
                quote = self.alpaca.get_latest_quote(symbol)
                price = float(quote.ask_price)
                print(f"[DataFetcher] {symbol} live price: ${price:.2f}")
                return price
            except Exception as e:
                print(f"[DataFetcher] Alpaca price fetch failed: {e}. Falling back to yfinance.")

        ticker = yf.Ticker(symbol)
        price  = ticker.fast_info["last_price"]
        print(f"[DataFetcher] {symbol} yfinance price: ${price:.2f}")
        return float(price)

    def get_tqqq_price(self) -> float:
        """Current TQQQ price."""
        return self.get_latest_price("TQQQ")

    def get_sqqq_price(self) -> float:
        """Current SQQQ price."""
        return self.get_latest_price("SQQQ")

    def get_vix(self) -> float:
        """
        Current VIX value.
        Always uses Yahoo Finance — VIX is not available on Alpaca.
        VIX is used as a secondary overlay in the position sizer.
        """
        try:
            vix       = yf.Ticker("^VIX")
            vix_value = vix.fast_info["last_price"]
            print(f"[DataFetcher] VIX: {vix_value:.2f}")
            return float(vix_value)
        except Exception as e:
            print(f"[DataFetcher] VIX fetch failed: {e}. Returning default 20.")
            return 20.0

    def get_execution_snapshot(self) -> dict:
        """
        Returns everything needed to execute a trade in one call.
        Call this at 3:50pm ET after the strategy signal is known.

        Returns:
            {
                "tqqq_price": float,
                "sqqq_price": float,
                "vix":        float,
                "timestamp":  str,
            }
        """
        print("[DataFetcher] Fetching execution snapshot...")
        snapshot = {
            "tqqq_price": self.get_tqqq_price(),
            "sqqq_price": self.get_sqqq_price(),
            "vix":        self.get_vix(),
            "timestamp":  datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        print(f"[DataFetcher] TQQQ: ${snapshot['tqqq_price']:.2f} | "
              f"SQQQ: ${snapshot['sqqq_price']:.2f} | "
              f"VIX: {snapshot['vix']:.2f}")
        return snapshot

    # ─────────────────────────────────────────
    # HISTORICAL DATA (backtesting)
    # ─────────────────────────────────────────

    def get_historical_data(self, symbol: str, start: str, end: str) -> pd.DataFrame:
        """
        Download full OHLCV history for TQQQ or SQQQ.
        Used by the backtesting engine to simulate P&L.

        Args:
            symbol: "TQQQ" or "SQQQ"
            start:  "2015-01-01"
            end:    "2024-01-01"

        Returns:
            DataFrame with columns: Open, High, Low, Close, Volume
        """
        print(f"[DataFetcher] Downloading {symbol} from {start} to {end}...")
        df = yf.download(symbol, start=start, end=end, auto_adjust=True, progress=False)
        if df.empty:
            raise ValueError(f"No data returned for {symbol}. Check symbol or date range.")
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        print(f"[DataFetcher] Got {len(df)} rows for {symbol}")
        return df

    def get_tqqq_history(self, period: str = "2y") -> pd.DataFrame:
        """TQQQ price history for backtesting."""
        df = yf.download("TQQQ", period=period, auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df

    def get_sqqq_history(self, period: str = "2y") -> pd.DataFrame:
        """SQQQ price history for backtesting."""
        df = yf.download("SQQQ", period=period, auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df

    def get_vix_history(self, start: str, end: str) -> pd.DataFrame:
        """
        Historical VIX values for a date range.
        Used by backtesting to apply VIX overlay on historical dates.
        """
        df = yf.download("^VIX", start=start, end=end, auto_adjust=True, progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df[["Close"]].rename(columns={"Close": "vix"})

    def get_signals_data_for_date(self, qqq_df, date, vix_df=None):
        """
        Backward-compatible wrapper: if only qqq_df and date are provided, use qqq_df for NDX and fallback VIX=20.
        If vix_df is provided, use the new logic for realistic signals.
        """
        if vix_df is not None:
            # Use new logic (realistic signals)
            try:
                ndx_row = qqq_df.loc[date]
            except KeyError:
                ndx_row = qqq_df.iloc[-1]
            close = ndx_row['Close']
            
            # Get historical data up to this date
            ndx_hist = qqq_df.loc[:date].copy()
            
            # Calculate indicators using config values
            ma20_series = ndx_hist['Close'].rolling(config.MA20_PERIOD).mean()
            ma50_series = ndx_hist['Close'].rolling(50).mean()
            ma100_series = ndx_hist['Close'].rolling(100).mean()
            ma250_series = ndx_hist['Close'].rolling(config.MA250_PERIOD).mean()
            bb_std_series = ndx_hist['Close'].rolling(config.BB_PERIOD).std()
            
            ma20 = ma20_series.iloc[-1]
            ma50 = ma50_series.iloc[-1] if len(ndx_hist) >= 50 else ma20
            ma100 = ma100_series.iloc[-1] if len(ndx_hist) >= 100 else ma50
            ma250 = ma250_series.iloc[-1] if len(ndx_hist) >= config.MA250_PERIOD else ma20
            bb_std = bb_std_series.iloc[-1]
            bb_upper = ma20 + config.BB_STD_DEV * bb_std
            bb_lower = ma20 - config.BB_STD_DEV * bb_std
            
            # MA Slopes (10-day % change in MA value)
            ma50_slope = 0.0
            ma100_slope = 0.0
            ma250_slope = 0.0
            
            if len(ma50_series) > 10:
                ma50_10_days_ago = ma50_series.iloc[-11]
                ma50_slope = ((ma50 - ma50_10_days_ago) / ma50_10_days_ago) * 100
            
            if len(ma100_series) > 10:
                ma100_10_days_ago = ma100_series.iloc[-11]
                ma100_slope = ((ma100 - ma100_10_days_ago) / ma100_10_days_ago) * 100
            
            if len(ma250_series) > 10:
                ma250_10_days_ago = ma250_series.iloc[-11]
                ma250_slope = ((ma250 - ma250_10_days_ago) / ma250_10_days_ago) * 100
            
            # ROC calculations
            roc_5d = ndx_hist['Close'].pct_change(5).iloc[-1] * 100 if len(ndx_hist) > 5 else 0.0
            roc_20d = ndx_hist['Close'].pct_change(20).iloc[-1] * 100 if len(ndx_hist) > 20 else 0.0
            roc_5d_prev = ndx_hist['Close'].pct_change(5).iloc[-2] * 100 if len(ndx_hist) > 6 else roc_5d
            
            # Distance calculations
            ndx_vs_ma20_pct = ((close - ma20) / ma20) * 100 if ma20 else 0.0
            ndx_vs_ma250_pct = ((close - ma250) / ma250) * 100 if ma250 else 0.0
            bb_vs_upper_pct = ((close - bb_upper) / bb_upper) * 100 if bb_upper else 0.0
            bb_vs_lower_pct = ((close - bb_lower) / bb_lower) * 100 if bb_lower else 0.0
            dist_ma250_pct = abs(ndx_vs_ma250_pct)
            
            # BB days above upper (count consecutive days)
            bb_upper_series_bool = ndx_hist['Close'] >= (ma20_series + 2.0 * bb_std_series)
            bb_days_above_upper = 0
            for val in reversed(bb_upper_series_bool.values[-20:]):  # Check last 20 days only
                if val:
                    bb_days_above_upper += 1
                else:
                    break
            
            # BB days below lower
            bb_lower_series_bool = ndx_hist['Close'] <= (ma20_series - 2.0 * bb_std_series)
            bb_days_below_lower = 0
            for val in reversed(bb_lower_series_bool.values[-20:]):
                if val:
                    bb_days_below_lower += 1
                else:
                    break
            
            # Days above MA250 (for persistence boost)
            days_above_ma250 = 0
            ma250_series_valid = ma250_series[ma250_series.notna()]
            if len(ma250_series_valid) > 0:
                price_vs_ma250 = ndx_hist['Close'] >= ma250_series
                for val in reversed(price_vs_ma250.values[-250:]):  # Check up to 250 days
                    if val:
                        days_above_ma250 += 1
                    else:
                        break
            
            # VIX for this date
            try:
                vix_row = vix_df.loc[date]
                vix = float(vix_row['vix'])
            except Exception:
                vix = 20.0
            
            return {
                'ndx_price': float(close),
                'qqq_price': float(close),
                'vix': float(vix),
                'ma20': float(ma20),
                'ma50': float(ma50),
                'ma100': float(ma100),
                'ma250': float(ma250),
                'ma50_slope': float(ma50_slope),
                'ma100_slope': float(ma100_slope),
                'ma250_slope': float(ma250_slope),
                'ndx_vs_ma250_pct': float(ndx_vs_ma250_pct),
                'ndx_vs_ma20_pct': float(ndx_vs_ma20_pct),
                'bb_vs_upper_pct': float(bb_vs_upper_pct),
                'bb_vs_lower_pct': float(bb_vs_lower_pct),
                'bb_days_above_upper': int(bb_days_above_upper),
                'bb_days_below_lower': int(bb_days_below_lower),
                'roc_5d': float(roc_5d),
                'roc_20d': float(roc_20d),
                'roc_5d_prev': float(roc_5d_prev),
                'dist_ma250_pct': float(dist_ma250_pct),
                'days_above_ma250': int(days_above_ma250),
            }
        else:
            # Legacy fallback: just qqq_df and date, with dummy values
            try:
                row = qqq_df.loc[date]
            except KeyError:
                row = qqq_df.iloc[-1]
            if hasattr(row, 'to_dict'):
                data = row.to_dict()
            else:
                data = dict(row)
            data['qqq_price'] = float(data.get('Close', data.get('qqq_price', 0.0)))
            data['vix'] = float(data.get('vix', 20.0))
            data.setdefault('ndx_vs_ma250_pct', 0.0)
            data.setdefault('ndx_vs_ma20_pct', 0.0)
            data.setdefault('bb_vs_upper_pct', 0.0)
            data.setdefault('bb_vs_lower_pct', 0.0)
            data.setdefault('bb_days_above_upper', 0)
            data.setdefault('bb_days_below_lower', 0)
            data.setdefault('roc_5d', 0.0)
            data.setdefault('roc_20d', 0.0)
            data.setdefault('dist_ma250_pct', 0.0)
            return data