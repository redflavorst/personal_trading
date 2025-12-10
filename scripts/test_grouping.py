import sys
sys.path.insert(0, '.')
import pandas as pd
from src.database.db_manager import DBManager
from src.logic.trade_grouper import TradeGrouper

# Get data
db = DBManager()
trades = db.get_trade_executions(legacy_format=True, only_filled=True)
print(f"Total trades fetched: {len(trades)}")

if trades:
    trades_df = pd.DataFrame(trades)

    # Check a specific stock with net=0 (should be fully closed)
    # Let's pick one example
    print("\n=== Checking a stock that should be fully closed ===")

    # Group by stock
    for stock_code in trades_df['stk_cd'].unique()[:5]:  # Check first 5 stocks
        stock_trades = trades_df[trades_df['stk_cd'] == stock_code].copy()
        stock_trades = stock_trades.sort_values(by=['ctr_dt', 'ctr_tm', 'ctr_no'])

        # Count buy/sell
        buy_count = len(stock_trades[stock_trades['io_tp'].astype(str) == '2'])
        sell_count = len(stock_trades[stock_trades['io_tp'].astype(str) == '1'])

        # Calculate net quantity
        buy_qty = stock_trades[stock_trades['io_tp'].astype(str) == '2']['ctr_qty'].sum()
        sell_qty = stock_trades[stock_trades['io_tp'].astype(str) == '1']['ctr_qty'].sum()

        print(f"\n{stock_trades.iloc[0]['stk_nm']} ({stock_code})")
        print(f"  Trades: {len(stock_trades)} (Buy: {buy_count}, Sell: {sell_count})")
        print(f"  Quantities: Buy={buy_qty}, Sell={sell_qty}, Net={buy_qty - sell_qty}")

        # Test grouping for this stock only
        positions = TradeGrouper.group_by_position(stock_trades)
        print(f"  Grouped into {len(positions)} position(s)")
        for i, pos in enumerate(positions):
            print(f"    Position {i+1}: Status={pos['status']}, P&L={pos['pnl']:.0f}, Qty={pos['qty']}")

print("\n=== Full grouping test ===")
all_positions = TradeGrouper.group_by_position(trades_df)
print(f"Total positions: {len(all_positions)}")
closed = [p for p in all_positions if p['status'] == 'CLOSED']
open_pos = [p for p in all_positions if p['status'] == 'OPEN']
print(f"Closed: {len(closed)}, Open: {len(open_pos)}")
