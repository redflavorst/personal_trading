from src.api.get_daily import KiwoomAPI
from src.database.db_manager import DBManager
from datetime import datetime, timedelta
import json

def main():
    # Initialize DB
    db = DBManager()
    print("Database initialized.")

    # Set date range (e.g., last 1 month)
    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=30)).strftime("%Y%m%d")
    
    print(f"Fetching trades from {start_date} to {end_date}...")
    
    # Fetch trades
    trades = KiwoomAPI.get_trade_history(start_date, end_date)
    print(f"Fetched {len(trades)} trades.")
    
    if not trades:
        print("No trades found or error occurred.")
        return

    # Save to DB
    saved_count = 0
    duplicate_count = 0
    for trade in trades:
        # Map API response to DB schema
        # API response keys: trde_dt, stk_nm, io_tp_nm, trde_qty_jwa_cnt, trde_amt, trde_no, stk_cd

        # Create a unique trade_id
        trade_id = f"{trade['trde_dt']}_{trade['trde_no']}"

        trade_data = {
            'trade_id': trade_id,
            'date': trade['trde_dt'],
            'stock_code': trade['stk_cd'],
            'stock_name': trade['stk_nm'],
            'order_type': trade['io_tp_nm'], # 매수/매도
            'quantity': int(trade['trde_qty_jwa_cnt'].replace(',', '')),
            'price': float(trade['trde_amt'].replace(',', '')) / int(trade['trde_qty_jwa_cnt'].replace(',', '')) if int(trade['trde_qty_jwa_cnt'].replace(',', '')) > 0 else 0,
            'order_no': trade['trde_no'],
            'fee': float(trade.get('cmsn', '0').replace(',', '')),
            'tax': float(trade.get('trde_agri_tax', '0').replace(',', '')) + float(trade.get('trde_tax', '0').replace(',', '')) # Sum taxes if multiple fields exist
        }

        success, is_duplicate = db.save_trade(trade_data)
        if success:
            if is_duplicate:
                duplicate_count += 1
            else:
                saved_count += 1

    print(f"Saved {saved_count} trades to database (Duplicates: {duplicate_count}).")
    
    # Verify by querying DB
    saved_trades = db.get_trades()
    print("\n--- Saved Trades in DB ---")
    for t in saved_trades:
        print(f"{t['date']} {t['stock_name']} {t['order_type']} {t['quantity']} @ {t['price']}")

if __name__ == "__main__":
    main()
