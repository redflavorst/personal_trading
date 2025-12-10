import sys
sys.path.insert(0, '.')
import pandas as pd
from src.database.db_manager import DBManager
from src.logic.trade_grouper import TradeGrouper
from src.logic.trade_stats import TradeStats

# Get data
db = DBManager()
trades = db.get_trade_executions(legacy_format=True, only_filled=True)
trades_df = pd.DataFrame(trades)
positions = TradeGrouper.group_by_position(trades_df)

# Check closed positions
closed_positions = [p for p in positions if p['status'] == 'CLOSED']
print(f"Total closed positions: {len(closed_positions)}")

# Calculate total P&L
total_pnl = sum(p['pnl'] for p in closed_positions)
print(f"Total P&L from all closed positions: {total_pnl:,.0f} KRW")

# Separate normal vs negative positions
normal_closed = []
negative_closed = []

for p in closed_positions:
    # Check if this is a negative position by looking at trades
    trades_list = p['trades']
    buy_qty = sum(t['ctr_qty'] for t in trades_list if str(t.get('io_tp', '')) == '2')
    sell_qty = sum(t['ctr_qty'] for t in trades_list if str(t.get('io_tp', '')) == '1')

    if sell_qty > buy_qty:
        negative_closed.append(p)
    else:
        normal_closed.append(p)

print(f"\nNormal closed positions: {len(normal_closed)}")
normal_pnl = sum(p['pnl'] for p in normal_closed)
print(f"P&L from normal positions: {normal_pnl:,.0f} KRW")

print(f"\nNegative closed positions (pre-existing holdings): {len(negative_closed)}")
negative_pnl = sum(p['pnl'] for p in negative_closed)
print(f"P&L from negative positions: {negative_pnl:,.0f} KRW")

# Check equity curve calculation
stats = TradeStats.calculate_statistics(positions)
equity_curve = stats['equity_curve']
if equity_curve['cumulative_pnl']:
    final_cumulative = equity_curve['cumulative_pnl'][-1]
    print(f"\nFinal cumulative P&L in equity curve: {final_cumulative:,.0f} KRW")
    print(f"Difference: {final_cumulative - total_pnl:,.0f} KRW")

# Show sample negative positions
if negative_closed:
    print(f"\n=== Sample negative positions (first 5) ===")
    for i, p in enumerate(negative_closed[:5]):
        trades_list = p['trades']
        buy_qty = sum(t['ctr_qty'] for t in trades_list if str(t.get('io_tp', '')) == '2')
        sell_qty = sum(t['ctr_qty'] for t in trades_list if str(t.get('io_tp', '')) == '1')
        print(f"\n{p['stock_name']} ({p['stock_code']})")
        print(f"  Buy: {buy_qty}, Sell: {sell_qty}, Net: {buy_qty - sell_qty}")
        print(f"  P&L: {p['pnl']:,.0f} KRW ({p['pnl_pct']:.2f}%)")
        print(f"  Exit date: {p['exit_date']}")
