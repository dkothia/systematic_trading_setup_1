import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import yfinance
import alpaca
import pandas
import numpy
import schedule
import dotenv
print('✅ All imports successful')


from dotenv import load_dotenv
# Point to the .env file in the parent folder (trading-bot/)
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '.env'))
key = os.getenv('ALPACA_API_KEY')
print('✅ API Key loaded:', key[:6] + '...' if key else '❌ NOT FOUND')



from broker.alpaca_client import AlpacaClient
client = AlpacaClient()
client.print_account_summary()



from data.fetcher import DataFetcher
fetcher = DataFetcher()
data = fetcher.get_signals_data()
print('QQQ Price:', data['qqq_price'])
print('MA200:    ', data['qqq_ma200'])
print('VIX:      ', data['vix'])
print('Signal direction:', 'BULLISH' if data['above_ma200'] else 'BEARISH')



from strategies.whitelight_strategy import WhitelightStrategy

print('\n--- WhitelightStrategy quick test ---')
try:
    whitelight = WhitelightStrategy()
    # Use current portfolio value and VIX from earlier fetch
    result = whitelight.run(portfolio_value=data['qqq_price']*10, vix=data['vix'])
    print('Whitelight result:', result)
except Exception as e:
    print('WhitelightStrategy test failed:', e)
