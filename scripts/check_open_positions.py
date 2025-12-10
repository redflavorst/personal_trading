import sys
sys.path.insert(0, '.')
import pandas as pd
from src.database.db_manager import DBManager
from src.logic.trade_grouper import TradeGrouper

# Get data
db = DBManager()
trades = db.get_trade_executions(legacy_format=True, only_filled=True)
print(f"Total trades fetched: {len(trades)}")

trades_df = pd.DataFrame(trades)
positions = TradeGrouper.group_by_position(trades_df)

print(f"\nTotal positions: {len(positions)}")

# Filter OPEN positions
open_positions = [p for p in positions if p['status'] == 'OPEN']
print(f"OPEN positions: {len(open_positions)}\n")

print("=== OPEN Positions Details ===")
for pos in open_positions:
    print(f"\nStock: {pos['stock_name']} ({pos['stock_code']})")
    print(f"  Entry Date: {pos['entry_date']}")
    print(f"  Quantity: {pos['qty']}")
    print(f"  Avg Buy Price: {pos['avg_buy_price']:.0f}")
    print(f"  Investment: {pos['initial_investment']:.0f}")

    # Show trades for this position
    trades_list = pos['trades']
    buy_count = sum(1 for t in trades_list if str(t.get('io_tp', '')) == '2')
    sell_count = sum(1 for t in trades_list if str(t.get('io_tp', '')) == '1')
    print(f"  Trades: {len(trades_list)} (Buy: {buy_count}, Sell: {sell_count})")

    # Calculate net quantity
    buy_qty = sum(t['ctr_qty'] for t in trades_list if str(t.get('io_tp', '')) == '2')
    sell_qty = sum(t['ctr_qty'] for t in trades_list if str(t.get('io_tp', '')) == '1')
    print(f"  Net Quantity: Buy={buy_qty}, Sell={sell_qty}, Remaining={buy_qty - sell_qty}")
