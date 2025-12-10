import sys
import os

# Add project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.api.get_daily import KiwoomAPI
from src.database.db_manager import DBManager
from datetime import datetime
import time

def main():
    # 1. Initialize DB
    db = DBManager()
    print("DB Initialized.")

    # 2. Target Stock: Protina (468530)
    stock_code = "468530"
    today = datetime.now().strftime("%Y%m%d")
    
    print(f"Fetching full daily chart for {stock_code}...")
    
    # 3. Fetch Data
    # Measure time
    start_time = time.time()
    daily_data = KiwoomAPI.get_full_daily_chart(stock_code, today)
    end_time = time.time()
    
    print(f"Fetched {len(daily_data)} records in {end_time - start_time:.2f} seconds.")
    
    if not daily_data:
        print("No data fetched.")
        return

    # 4. Transform Data for DB
    # API fields: dt, open_pric, high_pric, low_pric, cur_prc, trde_qty
    candles = []
    for item in daily_data:
        candles.append({
            'code': stock_code,
            'date': item['dt'],
            'open': int(item['open_pric']),
            'high': int(item['high_pric']),
            'low': int(item['low_pric']),
            'close': int(item['cur_prc']),
            'volume': int(item['trde_qty'])
        })
    
    # 5. Save to DB
    print("Saving to database...")
    if db.save_daily_candles(candles):
        print("Successfully saved to DB.")
    else:
        print("Failed to save to DB.")

    # 6. Verify
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM daily_candles WHERE code=?", (stock_code,))
    count = cursor.fetchone()[0]
    print(f"Total records in DB for {stock_code}: {count}")
    
    # Show last 5 records
    cursor.execute("SELECT * FROM daily_candles WHERE code=? ORDER BY date DESC LIMIT 5", (stock_code,))
    rows = cursor.fetchall()
    print("\n--- Recent 5 Candles ---")
    for row in rows:
        print(row)
        
    conn.close()

if __name__ == "__main__":
    main()
