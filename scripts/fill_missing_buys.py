"""
마이너스 포지션의 과거 매수 기록을 API로 가져와서 DB에 저장하는 스크립트
"""
import sys
sys.path.insert(0, '.')
import pandas as pd
from src.database.db_manager import DBManager
from src.logic.trade_grouper import TradeGrouper
from src.api.get_daily import KiwoomAPI

def find_negative_positions():
    """마이너스 포지션 찾기 (매도 > 매수)"""
    db = DBManager()
    trades = db.get_trade_executions(legacy_format=True, only_filled=True)
    trades_df = pd.DataFrame(trades)

    negative_stocks = []

    # Group by stock
    grouped = trades_df.groupby('stk_cd')

    for stock_code, group in grouped:
        buy_qty = group[group['io_tp'].astype(str) == '2']['ctr_qty'].sum()
        sell_qty = group[group['io_tp'].astype(str) == '1']['ctr_qty'].sum()

        if sell_qty > buy_qty:
            stock_name = group.iloc[0]['stk_nm']
            missing_qty = sell_qty - buy_qty

            negative_stocks.append({
                'code': stock_code,
                'name': stock_name,
                'buy_qty': buy_qty,
                'sell_qty': sell_qty,
                'missing_qty': missing_qty
            })

    return negative_stocks

def fetch_and_save_historical_buys(stock_code, stock_name, start_date="20240101", end_date="20241231"):
    """
    특정 종목의 과거 매수 기록을 API로 가져와서 DB에 저장
    """
    print(f"\n{'='*60}")
    print(f"종목: {stock_name} ({stock_code})")
    print(f"기간: {start_date} ~ {end_date}")
    print(f"{'='*60}")

    # API로 과거 거래내역 조회
    historical_trades = KiwoomAPI.get_trade_history(start_date, end_date, stock_code)

    if not historical_trades:
        print(f"WARNING: 조회된 과거 거래내역이 없습니다.")
        return 0, 0

    print(f"조회된 거래내역: {len(historical_trades)}건")

    # DB에 저장
    db = DBManager()
    saved_count = 0
    duplicate_count = 0

    for trade in historical_trades:
        # io_tp가 "2" (매수)인 것만 저장
        if str(trade.get('io_tp', '')) == '2':
            success, is_duplicate = db.save_trade_execution(trade)

            if success:
                if is_duplicate:
                    duplicate_count += 1
                else:
                    saved_count += 1

    print(f"OK 새로 저장: {saved_count}건")
    print(f"SKIP 중복 스킵: {duplicate_count}건")

    return saved_count, duplicate_count

def main():
    print("=" * 80)
    print("마이너스 포지션 과거 매수 기록 채우기")
    print("=" * 80)

    # 1. 마이너스 포지션 찾기
    print("\n[1단계] 마이너스 포지션 찾기...")
    negative_stocks = find_negative_positions()

    if not negative_stocks:
        print("OK 마이너스 포지션이 없습니다!")
        return

    print(f"\n총 {len(negative_stocks)}개 종목이 마이너스 포지션입니다:")
    print(f"\n{'종목코드':<10} {'종목명':<20} {'매수':<10} {'매도':<10} {'부족수량':<10}")
    print("-" * 70)
    for stock in negative_stocks:
        print(f"{stock['code']:<10} {stock['name']:<20} {stock['buy_qty']:<10} {stock['sell_qty']:<10} {stock['missing_qty']:<10}")

    # 2. 자동 진행 (사용자 확인 스킵)
    print("\n" + "=" * 80)
    print("과거 매수 기록을 자동으로 가져옵니다...")
    print("=" * 80)

    # 3. 각 종목별로 과거 데이터 가져오기
    print("\n[2단계] 과거 매수 기록 가져오기...")

    total_saved = 0
    total_duplicates = 0

    for stock in negative_stocks:
        saved, duplicates = fetch_and_save_historical_buys(
            stock['code'],
            stock['name'],
            start_date="20240101",  # 2024년 1월 1일부터
            end_date="20241231"      # 2024년 12월 31일까지
        )
        total_saved += saved
        total_duplicates += duplicates

    # 4. 결과 요약
    print("\n" + "=" * 80)
    print("OK 완료!")
    print("=" * 80)
    print(f"총 {len(negative_stocks)}개 종목 처리")
    print(f"새로 저장된 매수 기록: {total_saved}건")
    print(f"중복으로 스킵: {total_duplicates}건")
    print("\n이제 Trading Journal을 새로고침하면 정확한 손익이 표시됩니다.")

if __name__ == "__main__":
    main()
