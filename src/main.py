import argparse
import sys
import os

# Add project root to python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.processor import DataProcessor
from src.utils.config import Config

def main():
    parser = argparse.ArgumentParser(description='Kiwoom Stock Data Fetcher')
    parser.add_argument('--limit', type=int, help='Limit number of stocks to process (for testing)')
    args = parser.parse_args()

    try:
        Config.validate()
        
        df = DataProcessor.collect_stock_data(limit=args.limit)
        
        if not df.empty:
            DataProcessor.save_to_excel(df)
        else:
            print("No data collected.")
            
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()
