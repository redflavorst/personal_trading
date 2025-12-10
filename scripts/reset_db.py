"""
데이터베이스 초기화 스크립트
새로운 trade_executions 테이블을 생성합니다.
"""
import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from src.database.db_manager import DBManager

def main():
    print("=" * 50)
    print("데이터베이스 초기화 시작")
    print("=" * 50)

    db = DBManager()

    print("\n[1/2] 기존 테이블 삭제 및 새 테이블 생성 중...")
    db.init_db()

    print("[2/2] 완료!")
    print("\n생성된 테이블:")
    print("  - trade_executions (kt00015 API 전용)")
    print("  - order_executions (레거시 호환용)")
    print("  - journal")
    print("  - stock_info")
    print("  - daily_candles")

    print("\n" + "=" * 50)
    print("✅ 데이터베이스 초기화 완료!")
    print("=" * 50)
    print("\n이제 Streamlit 앱을 재시작하세요.")

if __name__ == "__main__":
    main()
