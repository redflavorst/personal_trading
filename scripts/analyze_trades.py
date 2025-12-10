import sqlite3
import pandas as pd

conn = sqlite3.connect('data/trades.db')

# Get all records
df = pd.read_sql_query("SELECT * FROM trade_executions", conn)
conn.close()

print(f"Total records in DB: {len(df)}")
print(f"\nRecords with trde_amt > 0: {len(df[df['trde_amt'] > 0])}")
print(f"Records with trde_amt = 0: {len(df[df['trde_amt'] == 0])}")

# Check for unique stock codes
print(f"\nUnique stock codes: {df['stk_cd'].nunique()}")

# Check io_tp distribution
print(f"\nio_tp distribution:")
print(df['io_tp'].value_counts())

# Filter only records with trde_amt > 0
df_filled = df[df['trde_amt'] > 0].copy()
print(f"\n\n=== Analysis of filled trades (trde_amt > 0) ===")
print(f"Total filled records: {len(df_filled)}")

# Check buy/sell distribution
df_filled['io_tp'] = df_filled['io_tp'].astype(str)
buy_count = len(df_filled[df_filled['io_tp'] == '2'])
sell_count = len(df_filled[df_filled['io_tp'] == '1'])
print(f"Buy trades (io_tp='2'): {buy_count}")
print(f"Sell trades (io_tp='1'): {sell_count}")
print(f"Net: {buy_count - sell_count}")

# Group by stock and see how many have matching buy/sell
grouped = df_filled.groupby('stk_cd').agg({
    'io_tp': lambda x: {
        'buy': len(x[x == '2']),
        'sell': len(x[x == '1']),
        'net': len(x[x == '2']) - len(x[x == '1'])
    }
}).reset_index()

grouped['buy_count'] = grouped['io_tp'].apply(lambda x: x['buy'])
grouped['sell_count'] = grouped['io_tp'].apply(lambda x: x['sell'])
grouped['net_position'] = grouped['io_tp'].apply(lambda x: x['net'])

print(f"\n=== Stock-level analysis ===")
print(f"Stocks with net = 0 (fully closed): {len(grouped[grouped['net_position'] == 0])}")
print(f"Stocks with net > 0 (long position): {len(grouped[grouped['net_position'] > 0])}")
print(f"Stocks with net < 0 (short or over-sold): {len(grouped[grouped['net_position'] < 0])}")

print(f"\n=== Top 10 stocks by trade count ===")
top_stocks = df_filled.groupby('stk_nm').size().sort_values(ascending=False).head(10)
for stock, count in top_stocks.items():
    stock_data = df_filled[df_filled['stk_nm'] == stock]
    buy_cnt = len(stock_data[stock_data['io_tp'] == '2'])
    sell_cnt = len(stock_data[stock_data['io_tp'] == '1'])
    print(f"{stock}: {count} trades (Buy: {buy_cnt}, Sell: {sell_cnt})")
