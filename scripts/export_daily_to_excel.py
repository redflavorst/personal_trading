import sys
import os
import pandas as pd
import sqlite3

# Add project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database.db_manager import DBManager

def main():
    stock_code = "468530" # Protina
    stock_name = "Protina"
    
    print(f"Exporting data for {stock_name} ({stock_code})...")
    
    db_path = "data/trades.db"
    
    # Connect to DB
    conn = sqlite3.connect(db_path)
    
    # Query data
    query = """
        SELECT date, open, high, low, close, volume 
        FROM daily_candles 
        WHERE code = ? 
        ORDER BY date DESC
    """
    
    df = pd.read_sql_query(query, conn, params=(stock_code,))
    conn.close()
    
    if df.empty:
        print("No data found for this stock.")
        return
        
    print(f"Found {len(df)} records.")
    
    # Save to Excel
    output_file = f"{stock_name}_{stock_code}_daily.xlsx"
    df.to_excel(output_file, index=False)
    
    print(f"Successfully exported to {output_file}")

if __name__ == "__main__":
    main()