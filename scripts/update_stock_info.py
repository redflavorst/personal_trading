import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.api.get_daily import KiwoomAPI
from src.database.db_manager import DBManager

def update_stock_info():
    print("Initializing DB Manager...")
    db = DBManager()
    
    print("Fetching KOSPI stock list...")
    kospi_list = KiwoomAPI.get_stock_list('0')
    print(f"Found {len(kospi_list)} KOSPI stocks.")
    if kospi_list:
        print(f"Sample data: {kospi_list[0]}")
    
    print("Fetching KOSDAQ stock list...")
    kosdaq_list = KiwoomAPI.get_stock_list('10')
    print(f"Found {len(kosdaq_list)} KOSDAQ stocks.")
    
    # Format data for DB
    # API returns: {'stk_cd': '...', 'stk_nm': '...'}
    # DB expects: {'code': '...', 'name': '...', 'market': '...'}
    
    stock_data = []
    
    for item in kospi_list:
        stock_data.append({
            'code': item['code'],
            'name': item['name'],
            'market': 'KOSPI'
        })
        
    for item in kosdaq_list:
        stock_data.append({
            'code': item['code'],
            'name': item['name'],
            'market': 'KOSDAQ'
        })
        
    print(f"Saving {len(stock_data)} stocks to database...")
    if db.save_stock_info(stock_data):
        print("Successfully saved stock info.")
    else:
        print("Failed to save stock info.")

if __name__ == "__main__":
    update_stock_info()
