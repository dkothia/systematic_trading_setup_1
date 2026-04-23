import os
import csv
import smtplib
import traceback
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import config

load_dotenv()


class Alerts:
    """
    Keeps you informed about everything the bot does.
    Every trade, signal, error, and daily summary gets logged and optionally emailed.
    """

    def __init__(self):
        self.email_sender   = os.getenv("EMAIL_SENDER")
        self.email_password = os.getenv("EMAIL_PASSWORD")
        self.email_receiver = os.getenv("EMAIL_RECEIVER")
        self.sns_topic_arn  = os.getenv("AWS_SNS_TOPIC_ARN")
        self.channel        = config.NOTIFICATION_CHANNEL

        # Create logs directory if it doesn't exist
        os.makedirs(config.LOG_DIR, exist_ok=True)

    # ─────────────────────────────────────────
    # TRADE ALERT
    # ─────────────────────────────────────────

    def trade_executed(self, trade_result: dict, portfolio_value: float, signal_data: dict):
        """
        Called immediately after every trade execution.
        Logs the trade and sends a notification.

        Args:
            trade_result:    dict returned by OrderManager.execute_signal()
            portfolio_value: current portfolio value after trade
            signal_data:     raw market data dict from DataFetcher
        """
        timestamp  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        from_pos   = trade_result.get("from", "CASH")
        to_pos     = trade_result.get("to", "CASH")
        shares     = trade_result.get("shares", 0)
        price      = trade_result.get("price", 0)
        status     = trade_result.get("status", "UNKNOWN")

        emoji = "🟢" if to_pos == "TQQQ" else ("🔴" if to_pos == "SQQQ" else "⚪")

        message = (
            f"{emoji} TRADE {status} — {timestamp}\n"
            f"{'─'*45}\n"
            f"  Rotation   : {from_pos} → {to_pos}\n"
            f"  Shares     : {shares}\n"
            f"  Price      : ${price:.2f}\n"
            f"  Value      : ${portfolio_value:,.2f}\n"
            f"  QQQ Price  : ${signal_data.get('qqq_price', 0):.2f}\n"
            f"  QQQ MA200  : ${signal_data.get('qqq_ma200', 0):.2f}\n"
            f"  VIX        : {signal_data.get('vix', 0):.1f}\n"
        )

        self._log_to_console(message)
        self._log_trade_to_csv(timestamp, trade_result, portfolio_value, signal_data)

        if config.NOTIFY_ON_TRADE:
            subject = f"[Trading Bot] Trade {status}: {from_pos} → {to_pos}"
            self._send(subject, message)

    # ─────────────────────────────────────────
    # DAILY SUMMARY
    # ─────────────────────────────────────────

    def daily_summary(self, portfolio_value: float, signal: str, signal_data: dict, holding: str):
        """
        End-of-day summary. Shows where the portfolio stands
        and what signal is set for tomorrow.
        """
        timestamp = datetime.now().strftime("%Y-%m-%d")

        message = (
            f"📊 DAILY SUMMARY — {timestamp}\n"
            f"{'─'*45}\n"
            f"  Portfolio  : ${portfolio_value:,.2f}\n"
            f"  Holding    : {holding}\n"
            f"  Signal     : {signal}\n"
            f"  QQQ Price  : ${signal_data.get('qqq_price', 0):.2f}\n"
            f"  QQQ MA200  : ${signal_data.get('qqq_ma200', 0):.2f}\n"
            f"  VIX        : {signal_data.get('vix', 0):.1f}\n"
            f"  Above MA200: {'✅ Yes' if signal_data.get('above_ma200') else '❌ No'}\n"
        )

        self._log_to_console(message)
        self._log_signal_to_csv(timestamp, signal, signal_data, portfolio_value)

        if config.NOTIFY_DAILY_SUMMARY:
            subject = f"[Trading Bot] Daily Summary — Holding: {holding}"
            self._send(subject, message)

    # ─────────────────────────────────────────
    # ERROR ALERT
    # ─────────────────────────────────────────

    def error(self, error: Exception, context: str = ""):
        """
        Called when the bot crashes or something unexpected happens.
        Always logs. Sends notification if NOTIFY_ON_ERROR is True.
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tb        = traceback.format_exc()

        message = (
            f"🚨 BOT ERROR — {timestamp}\n"
            f"{'─'*45}\n"
            f"  Context : {context}\n"
            f"  Error   : {str(error)}\n"
            f"  Trace   :\n{tb}\n"
        )

        self._log_to_console(message)
        self._log_error(message)

        if config.NOTIFY_ON_ERROR:
            subject = f"[Trading Bot] 🚨 ERROR: {str(error)[:60]}"
            self._send(subject, message)

    # ─────────────────────────────────────────
    # CIRCUIT BREAKER ALERT
    # ─────────────────────────────────────────

    def circuit_breaker_tripped(self, portfolio_value: float, peak_value: float, drawdown: float):
        """Special high-priority alert when circuit breaker triggers."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        message = (
            f"⛔ CIRCUIT BREAKER TRIPPED — {timestamp}\n"
            f"{'─'*45}\n"
            f"  Peak Value  : ${peak_value:,.2f}\n"
            f"  Current     : ${portfolio_value:,.2f}\n"
            f"  Drawdown    : {drawdown:.1%}\n"
            f"  Action      : ALL TRADING HALTED\n"
            f"\n"
            f"  You must manually review and reset the circuit\n"
            f"  breaker before trading resumes.\n"
        )

        self._log_to_console(message)
        self._log_error(message)

        # Always send this regardless of NOTIFY_ON_TRADE setting
        subject = "[Trading Bot] ⛔ CIRCUIT BREAKER TRIPPED — Trading Halted"
        self._send(subject, message)

    # ─────────────────────────────────────────
    # LOGGING
    # ─────────────────────────────────────────

    def _log_to_console(self, message: str):
        """Always print to terminal."""
        print(f"\n{'═'*50}")
        print(message)
        print(f"{'═'*50}\n")

    def _log_trade_to_csv(
        self,
        timestamp:       str,
        trade_result:    dict,
        portfolio_value: float,
        signal_data:     dict
    ):
        """Append trade to trades.csv — permanent record of every trade ever made."""
        file_exists = os.path.isfile(config.TRADES_LOG)

        with open(config.TRADES_LOG, "a", newline="") as f:
            writer = csv.writer(f)

            if not file_exists:
                writer.writerow([
                    "timestamp", "status", "from", "to",
                    "shares", "price", "dollar_amount",
                    "portfolio_value", "qqq_price",
                    "qqq_ma200", "vix"
                ])

            writer.writerow([
                timestamp,
                trade_result.get("status"),
                trade_result.get("from"),
                trade_result.get("to"),
                trade_result.get("shares"),
                trade_result.get("price"),
                trade_result.get("dollar_amount"),
                portfolio_value,
                signal_data.get("qqq_price"),
                signal_data.get("qqq_ma200"),
                signal_data.get("vix")
            ])

        print(f"[Alerts] Trade logged to {config.TRADES_LOG}")

    def _log_signal_to_csv(
        self,
        timestamp:       str,
        signal:          str,
        signal_data:     dict,
        portfolio_value: float
    ):
        """Append daily signal to signals.csv — even if no trade was placed."""
        file_exists = os.path.isfile(config.SIGNALS_LOG)

        with open(config.SIGNALS_LOG, "a", newline="") as f:
            writer = csv.writer(f)

            if not file_exists:
                writer.writerow([
                    "timestamp", "signal", "portfolio_value",
                    "qqq_price", "qqq_ma50", "qqq_ma200",
                    "vix", "above_ma200"
                ])

            writer.writerow([
                timestamp,
                signal,
                portfolio_value,
                signal_data.get("qqq_price"),
                signal_data.get("qqq_ma50"),
                signal_data.get("qqq_ma200"),
                signal_data.get("vix"),
                signal_data.get("above_ma200")
            ])

    def _log_error(self, message: str):
        """Append to errors.log."""
        with open(config.ERRORS_LOG, "a") as f:
            f.write(message + "\n")

    # ─────────────────────────────────────────
    # SEND NOTIFICATION
    # ─────────────────────────────────────────

    def _send(self, subject: str, body: str):
        """Route notification to correct channel based on config."""
        if self.channel in ("email", "both"):
            self._send_email(subject, body)
        if self.channel in ("sns", "both"):
            self._send_sns(subject, body)

    def _send_email(self, subject: str, body: str):
        """Send email via Gmail SMTP."""
        if not all([self.email_sender, self.email_password, self.email_receiver]):
            print("[Alerts] Email not configured. Skipping.")
            return

        try:
            msg                    = MIMEMultipart()
            msg["From"]            = self.email_sender
            msg["To"]              = self.email_receiver
            msg["Subject"]         = subject
            msg.attach(MIMEText(body, "plain"))

            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(self.email_sender, self.email_password)
                server.sendmail(self.email_sender, self.email_receiver, msg.as_string())

            print(f"[Alerts] ✅ Email sent: {subject}")

        except Exception as e:
            print(f"[Alerts] ❌ Email failed: {e}")

    def _send_sns(self, subject: str, body: str):
        """Send SMS/notification via AWS SNS. Used when deployed to Lambda."""
        if not self.sns_topic_arn:
            print("[Alerts] SNS topic ARN not configured. Skipping.")
            return

        try:
            import boto3
            sns = boto3.client("sns", region_name=os.getenv("AWS_REGION", "us-east-1"))
            sns.publish(
                TopicArn=self.sns_topic_arn,
                Subject=subject[:100],
                Message=body
            )
            print(f"[Alerts] ✅ SNS notification sent.")

        except Exception as e:
            print(f"[Alerts] ❌ SNS failed: {e}")