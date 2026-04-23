import os
import json
from strategies.whitelight_strategy import WhitelightStrategy
from broker.alpaca_client import AlpacaClient
from broker.order_manager import OrderManager

def lambda_handler(event, context):
    """
    AWS Lambda entry point for live trading.
    Initializes the trading strategy, checks for signals, and places trades via Alpaca.
    """
    # Initialize strategy and broker
    strategy = WhitelightStrategy()
    alpaca = AlpacaClient(
        api_key=os.environ.get('APCA_API_KEY_ID', ''),
        api_secret=os.environ.get('APCA_API_SECRET_KEY', ''),
        base_url=os.environ.get('APCA_API_BASE_URL', 'https://paper-api.alpaca.markets')
    )
    order_manager = OrderManager(alpaca)

    # Generate live trading signal (strategy should implement get_live_signal)
    signal, position_size = strategy.get_live_signal()

    # Place order if needed
    if signal in ("TQQQ", "SQQQ"):
        order_manager.execute_trade(signal, position_size)
        result = {
            "status": "trade_executed",
            "signal": signal,
            "size": position_size
        }
    else:
        result = {
            "status": "no_trade",
            "signal": signal
        }

    return {
        'statusCode': 200,
        'body': json.dumps(result)
    }