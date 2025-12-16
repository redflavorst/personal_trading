import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from src.api.get_daily import KiwoomAPI
from src.database.db_manager import DBManager


def render_update(db):
    """
    매매내역 다운로드 탭 UI
    """
    st.subheader("📥 매매내역 다운로드")

    st.markdown("""
    키움증권 API를 통해 매매내역을 다운로드하여 데이터베이스에 저장합니다.
    """)

    # 날짜 범위 선택
    st.markdown("### 📅 조회 기간 설정")
    col1, col2 = st.columns(2)

    with col1:
        start_date = st.date_input(
            "시작일",
            value=datetime.now() - timedelta(days=30),
            max_value=datetime.now()
        )

    with col2:
        end_date = st.date_input(
            "종료일",
            value=datetime.now(),
            max_value=datetime.now()
        )

    # 유효성 검사
    if start_date > end_date:
        st.error("시작일은 종료일보다 이전이어야 합니다.")
        return

    # 현재 DB 통계 (다운로드 전)
    st.markdown("### 📊 현재 데이터베이스 통계")
    ledger_data = db.get_trade_ledger()
    activity_count = db.get_trading_activity_count()
    expense_count = db.get_expense_log_count()

    col_stat1, col_stat2, col_stat3 = st.columns(3)
    with col_stat1:
        st.metric("원장(trade_ledger)", f"{len(ledger_data)}건")
    with col_stat2:
        st.metric("매매(trading_activity)", f"{activity_count}건")
    with col_stat3:
        st.metric("비용(expense_log)", f"{expense_count}건")

    # 다운로드 버튼
    st.markdown("---")

    if st.button("🔄 매매내역 다운로드 시작", type="primary", use_container_width=True):
        download_trade_history_ledger(db, start_date, end_date)

    # 최근 매매내역 반영 버튼
    st.markdown("### 🚀 빠른 업데이트")
    st.markdown("마지막 저장된 거래일부터 오늘까지의 매매내역을 자동으로 다운로드합니다.")

    if st.button("⚡ 최근 매매내역 반영", use_container_width=True):
        download_recent_trades_ledger(db)


def download_recent_trades_ledger(db):
    """
    최근 저장된 거래일부터 오늘까지의 매매내역 다운로드 (trade_ledger용)
    """
    # 1. 최근 거래일 조회
    latest_date = db.get_trade_ledger_latest_date()

    if not latest_date:
        st.warning("⚠️ 저장된 거래내역이 없습니다. 먼저 '매매내역 다운로드'를 이용해주세요.")
        return

    # 2. 시작일 = 최근 거래일 (중복은 UNIQUE 제약으로 자동 제외)
    start_date = datetime.strptime(latest_date, "%Y%m%d")
    end_date = datetime.now()

    # 3. 날짜 검증
    if start_date.date() > end_date.date():
        st.info(f"ℹ️ 이미 최신 데이터입니다. (마지막 거래일: {latest_date})")
        return

    # 4. 안내 메시지
    st.info(f"📅 조회 범위: {start_date.strftime('%Y-%m-%d')} ~ {end_date.strftime('%Y-%m-%d')}")
    st.info(f"💡 마지막 저장된 거래일: {latest_date}")

    # 5. download_trade_history_ledger 함수 호출
    download_trade_history_ledger(db, start_date.date(), end_date.date())


def download_recent_trades(db):
    """
    최근 저장된 거래일부터 오늘까지의 매매내역 다운로드 (기존 호환용)
    """
    # 1. 최근 거래일 조회
    latest_date = db.get_latest_trade_date()

    if not latest_date:
        st.warning("⚠️ 저장된 거래내역이 없습니다. 먼저 '매매내역 다운로드'를 이용해주세요.")
        return

    # 2. 시작일 = 최근 거래일 (중복은 INSERT OR IGNORE로 자동 제외)
    start_date = datetime.strptime(latest_date, "%Y%m%d")
    end_date = datetime.now()

    # 3. 날짜 검증
    if start_date.date() > end_date.date():
        st.info(f"ℹ️ 이미 최신 데이터입니다. (마지막 거래일: {latest_date})")
        return

    # 4. 안내 메시지
    st.info(f"📅 조회 범위: {start_date.strftime('%Y-%m-%d')} ~ {end_date.strftime('%Y-%m-%d')}")
    st.info(f"💡 마지막 저장된 거래일: {latest_date}")

    # 5. 기존 download_trade_history 함수 호출
    download_trade_history(db, start_date.date(), end_date.date())


def download_trade_history(db, start_date, end_date):
    """
    매매내역 다운로드 및 저장 로직
    """
    start_date_str = start_date.strftime("%Y%m%d")
    end_date_str = end_date.strftime("%Y%m%d")

    # 진행 상황 표시
    progress_placeholder = st.empty()
    status_placeholder = st.empty()
    saving_header_placeholder = st.empty()

    try:
        # 1. API 호출
        status_placeholder.info(f"📡 API 호출 중... ({start_date_str} ~ {end_date_str})")

        trades = KiwoomAPI.get_trade_history(start_date_str, end_date_str)

        # 디버깅: API 응답 확인
        st.write(f"**디버그: API 응답 데이터 개수: {len(trades) if trades else 0}**")
        if trades and len(trades) > 0:
            st.write("**디버그: 첫 번째 레코드 샘플:**")
            st.json(trades[0])

        if not trades:
            status_placeholder.empty()
            st.warning("⚠️ 조회된 매매내역이 없습니다.")
            st.info("📝 확인사항:\n- 해당 기간에 실제 거래 내역이 있는지 확인\n- 키움 API 인증이 정상인지 확인\n- 계좌번호가 올바르게 설정되어 있는지 확인")
            return

        status_placeholder.success(f"✅ API 호출 완료: {len(trades)}건 조회됨")

        # 2. 데이터 저장
        saving_header_placeholder.markdown("### 💾 데이터 저장 중...")

        progress_bar = progress_placeholder.progress(0)

        saved_count = 0
        duplicate_count = 0
        error_count = 0
        total_count = len(trades)

        # 미리보기용 데이터
        preview_data = []

        for idx, trade in enumerate(trades):
            try:
                # 필터링: 체결수량이 0이면 스킵 (미체결 주문 제외)
                trde_qty_str = str(trade.get('trde_qty_jwa_cnt', '0')).replace(',', '').strip()
                if not trde_qty_str or trde_qty_str == '':
                    trde_qty_str = '0'
                trde_qty = int(trde_qty_str)
                if trde_qty == 0:
                    continue

                # kt00015 API 원본 데이터를 그대로 새 테이블에 저장
                success, is_duplicate = db.save_trade_execution(trade)

                if success:
                    if is_duplicate:
                        duplicate_count += 1
                    else:
                        saved_count += 1
                        # 미리보기용 데이터 (표시용으로 간단히 변환)
                        preview_data.append({
                            'trde_dt': trade.get('trde_dt', ''),
                            'proc_tm': trade.get('proc_tm', ''),
                            'stk_nm': trade.get('stk_nm', ''),
                            'io_tp_nm': trade.get('io_tp_nm', ''),
                            'trde_qty_jwa_cnt': trde_qty,
                            'trde_unit': float(str(trade.get('trde_unit', '0')).replace(',', '')),
                            'cmsn': float(str(trade.get('cmsn', '0')).replace(',', '')),
                            'fc_trde_tax': float(str(trade.get('fc_trde_tax', '0')).replace(',', '')),
                            'stk_cd': trade.get('stk_cd', ''),
                            'trde_no': trade.get('trde_no', '')
                        })
                else:
                    error_count += 1

            except Exception as e:
                error_count += 1
                st.error(f"데이터 처리 오류 (거래번호: {trade.get('trde_no', 'N/A')}): {e}")

            # 진행률 업데이트
            progress = (idx + 1) / total_count
            progress_bar.progress(progress)

        # 저장 완료 후 진행 관련 UI 제거
        progress_placeholder.empty()
        saving_header_placeholder.empty()
        status_placeholder.empty()

        # 3. 결과 표시
        st.markdown("---")
        st.markdown("### 📈 다운로드 결과")

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("총 조회", f"{total_count}건")
        col2.metric("신규 저장", f"{saved_count}건", delta=saved_count)
        col3.metric("중복", f"{duplicate_count}건")
        col4.metric("오류", f"{error_count}건", delta=-error_count if error_count > 0 else 0)

        # 성공 메시지
        if saved_count > 0:
            st.success(f"✅ 매매내역 다운로드 완료! {saved_count}건이 새로 저장되었습니다.")
        elif duplicate_count > 0 and error_count == 0:
            st.info("ℹ️ 모든 데이터가 이미 존재합니다. (중복)")

        if error_count > 0:
            st.warning(f"⚠️ {error_count}건의 데이터 저장 중 오류가 발생했습니다.")

        # 4. 다운로드한 데이터 미리보기
        if preview_data:
            st.markdown("### 👀 신규 저장된 데이터 미리보기")
            df_preview = pd.DataFrame(preview_data)

            # 컬럼 순서 정리 (kt00015 필드)
            column_order = ['trde_dt', 'proc_tm', 'stk_nm', 'io_tp_nm', 'trde_qty_jwa_cnt', 'trde_unit', 'cmsn', 'fc_trde_tax', 'stk_cd', 'trde_no']
            df_preview = df_preview[column_order]

            # 컬럼명 한글화
            df_preview.columns = ['거래일', '처리시간', '종목명', '매매구분', '거래수량', '거래단가', '수수료', '거래세', '종목코드', '거래번호']

            # 숫자 포맷팅
            df_preview['거래단가'] = df_preview['거래단가'].apply(lambda x: f"{x:,.0f}")
            df_preview['수수료'] = df_preview['수수료'].apply(lambda x: f"{x:,.0f}")
            df_preview['거래세'] = df_preview['거래세'].apply(lambda x: f"{x:,.0f}")

            st.dataframe(df_preview, width='stretch', hide_index=True)

        # 5. 다운로드 후 DB 통계
        st.markdown("---")
        st.markdown("### 📊 업데이트된 데이터베이스 통계")
        updated_trades = db.get_trade_executions()
        st.success(f"현재 저장된 거래내역: **{len(updated_trades)}건** (이전: {len(updated_trades) - saved_count}건)")

    except Exception as e:
        status_placeholder.error(f"❌ 오류 발생: {e}")
        st.exception(e)


def download_trade_history_ledger(db, start_date, end_date):
    """
    매매내역 다운로드 및 trade_ledger 테이블에 저장 (kt00015 전체 필드)
    """
    start_date_str = start_date.strftime("%Y%m%d")
    end_date_str = end_date.strftime("%Y%m%d")

    # 진행 상황 표시
    progress_placeholder = st.empty()
    status_placeholder = st.empty()

    try:
        # 1. API 호출
        status_placeholder.info(f"📡 kt00015 API 호출 중... ({start_date_str} ~ {end_date_str})")

        # kt00015 API는 전체 응답을 반환
        import requests
        from src.api.auth import KiwoomAuth
        from src.utils.config import Config
        import time

        url = f"{Config.API_BASE_URL}/api/dostk/acnt"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'kt00015'

        data = {
            "strt_dt": start_date_str,
            "end_dt": end_date_str,
            "tp": "0",
            "stk_cd": "",
            "crnc_cd": "",
            "gds_tp": "0",
            "frgn_stex_code": "",
            "dmst_stex_tp": "%"
        }

        all_trades = []
        account_no = None

        while True:
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            result = response.json()

            # 계좌번호 저장
            if account_no is None:
                account_no = result.get('acnt_no', '')

            trades = result.get('trst_ovrl_trde_prps_array', [])
            all_trades.extend(trades)

            # Pagination
            cont_yn = response.headers.get('cont-yn', 'N')
            next_key = response.headers.get('next-key')

            if cont_yn == 'Y' and next_key:
                headers['cont-yn'] = 'Y'
                headers['next-key'] = next_key
                time.sleep(0.1)
            else:
                break

        if not all_trades:
            status_placeholder.empty()
            st.warning("⚠️ 조회된 거래내역이 없습니다.")
            return

        status_placeholder.success(f"✅ API 호출 완료: {len(all_trades)}건 조회됨 (계좌: {account_no})")

        # 2. 데이터 저장
        st.markdown("### 💾 trade_ledger 테이블에 저장 중...")
        progress_bar = progress_placeholder.progress(0)

        saved_count = 0
        duplicate_count = 0
        total_count = len(all_trades)

        for idx, trade in enumerate(all_trades):
            success, is_dup = db.save_trade_ledger(trade, account_no)
            if success:
                if is_dup:
                    duplicate_count += 1
                else:
                    saved_count += 1

            progress = (idx + 1) / total_count
            progress_bar.progress(progress)

        progress_placeholder.empty()

        # 3. 결과 표시
        st.markdown("---")
        st.markdown("### 📈 다운로드 결과")

        col1, col2, col3 = st.columns(3)
        col1.metric("총 조회", f"{total_count}건")
        col2.metric("신규 저장", f"{saved_count}건", delta=saved_count if saved_count > 0 else None)
        col3.metric("중복 스킵", f"{duplicate_count}건")

        if saved_count > 0:
            st.success(f"✅ trade_ledger에 {saved_count}건 저장 완료!")
        elif duplicate_count > 0:
            st.info("ℹ️ 모든 데이터가 이미 존재합니다. (중복)")

        # 4. 미리보기
        if saved_count > 0:
            st.markdown("### 👀 저장된 데이터 미리보기")
            recent_data = db.get_trade_ledger(start_date_str, end_date_str)[:20]

            if recent_data:
                preview_df = pd.DataFrame([{
                    '거래일': r['trde_dt'],
                    '시간': r['proc_tm'],
                    '종목명': r['stk_nm'],
                    '거래종류': r['trde_kind_nm'],
                    '입출유형': r['io_tp_nm'],
                    '수량': r['trde_qty_jwa_cnt'],
                    '단가': f"{r['trde_unit']:,.0f}" if r['trde_unit'] else '',
                    '거래금액': f"{r['trde_amt']:,.0f}" if r['trde_amt'] else '',
                    '정산금액': f"{r['exct_amt']:,.0f}" if r['exct_amt'] else '',
                } for r in recent_data])

                st.dataframe(preview_df, use_container_width=True, hide_index=True)

        # 5. 업데이트된 통계
        st.markdown("---")
        st.markdown("### 📊 업데이트된 데이터베이스 통계")
        updated_ledger = db.get_trade_ledger()
        updated_activity = db.get_trading_activity_count()
        updated_expense = db.get_expense_log_count()

        col_result1, col_result2, col_result3 = st.columns(3)
        with col_result1:
            st.metric("원장(trade_ledger)", f"{len(updated_ledger)}건")
        with col_result2:
            st.metric("매매(trading_activity)", f"{updated_activity}건")
        with col_result3:
            st.metric("비용(expense_log)", f"{updated_expense}건")

    except Exception as e:
        status_placeholder.error(f"❌ 오류 발생: {e}")
        st.exception(e)
