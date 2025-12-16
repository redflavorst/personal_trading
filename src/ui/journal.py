import streamlit as st
import pandas as pd
from src.api.get_daily import KiwoomAPI
from src.logic.trade_analyzer import TradeAnalyzer
from src.logic.position_manager import PositionManager
from datetime import datetime, timedelta, date
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def render_journal(db):
    st.subheader("Trading Journal")

    # TradeAnalyzer 초기화
    analyzer = TradeAnalyzer(db)

    # 연도 선택
    current_year = datetime.now().year
    years = list(range(current_year, 2023, -1))  # 2024~현재
    selected_year = st.selectbox("연도 선택", years, index=0)

    # PositionManager 초기화
    pm = PositionManager(db)

    # 서브탭 생성
    sub_tab1, sub_tab2, sub_tab3, sub_tab4, sub_tab5, sub_tab6, sub_tab7 = st.tabs([
        "📊 Overview",
        "📉 누적손익",
        "🏆 포지션 순위",
        "📋 종목별/일별 상세",
        "📝 Position Details",
        "💰 Expense Analysis",
        "🔍 실현손익 비교"
    ])

    with sub_tab1:
        render_statistics_overview(selected_year, db, pm)

    with sub_tab2:
        render_cumulative_pnl_tab(pm, selected_year)

    with sub_tab3:
        render_position_ranking_tab(pm, selected_year)

    with sub_tab4:
        render_trade_details_tab(pm, selected_year)

    with sub_tab5:
        render_position_details(analyzer, selected_year)

    with sub_tab6:
        render_expense_analysis(analyzer, selected_year)

    with sub_tab7:
        render_realized_pnl_comparison(pm, selected_year)


def render_statistics_overview(year, db, pm):
    """서브탭 1: 전체 통계 Overview"""
    st.markdown(f"### 📊 {year}년 Trading Performance")

    # 손익 데이터 계산 (PositionManager 사용)
    pm_result = pm.calculate_pnl(year)
    pm_summary = pm_result['summary']
    closed_positions = pm_result['closed_positions']

    # 포지션 기준 통계 계산
    win_positions = [p for p in closed_positions if p.total_net_pnl > 0]
    loss_positions = [p for p in closed_positions if p.total_net_pnl < 0]

    total_positions = len(closed_positions)
    win_count = len(win_positions)
    loss_count = len(loss_positions)
    win_rate = (win_count / total_positions * 100) if total_positions > 0 else 0

    avg_win = sum(p.total_net_pnl for p in win_positions) / win_count if win_count else 0
    avg_loss = sum(p.total_net_pnl for p in loss_positions) / loss_count if loss_count else 0
    total_win = sum(p.total_net_pnl for p in win_positions)
    total_loss = abs(sum(p.total_net_pnl for p in loss_positions))

    # 보유 종목 (미실현 손익) 섹션
    render_open_positions_summary(db)
    st.markdown("---")

    # 1. Performance Summary (주요 지표) - 포지션 기준
    st.markdown("#### Performance Summary (Realized)")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "청산 포지션",
            f"{total_positions}건",
            help="해당 연도에 완전 청산된 포지션 수"
        )

    with col2:
        st.metric(
            "승률",
            f"{win_rate:.1f}%",
            help=f"승: {win_count}건 / 패: {loss_count}건"
        )

    with col3:
        # 손익비 계산
        rr_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else 0
        st.metric(
            "평균 손익비",
            f"{rr_ratio:.2f}",
            help=f"평균 수익: {avg_win:,.0f}원 / 평균 손실: {avg_loss:,.0f}원"
        )

    with col4:
        # Profit Factor
        profit_factor = total_win / total_loss if total_loss > 0 else 0
        st.metric(
            "Profit Factor",
            f"{profit_factor:.2f}",
            help="총 이익 / 총 손실 (1.0 이상이면 수익)"
        )

    st.markdown("---")

    # 2. P&L Summary (손익 요약)
    st.markdown("#### P&L Summary")
    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "총 매매손익 (Gross)",
            f"₩{pm_summary['total_gross_pnl']:,.0f}",
            help="수수료/세금 차감 후 순수 매매 손익"
        )

    with col2:
        st.metric(
            "총 비용 (이자)",
            f"₩{pm_summary['total_interest']:,.0f}",
            delta=f"-{pm_summary['total_interest']:,.0f}",
            delta_color="inverse",
            help="융자이자 비용 합계"
        )

    with col3:
        st.metric(
            "순손익 (Net P&L)",
            f"₩{pm_summary['total_net_pnl']:,.0f}",
            help="매매손익 - 이자비용"
        )

    st.markdown("---")

    # 3. 종목별 손익 기여도 (PositionManager 기반)
    st.markdown("#### 종목별 손익 기여도 (Top 10)")
    contribution = pm.get_stock_contribution(year)

    if contribution:
        # 상위 10개 + 기타
        top_items = contribution[:10]
        others = contribution[10:]

        names = [item['stock_name'] for item in top_items]
        values = [item['net_pnl'] for item in top_items]

        if others:
            names.append('기타')
            values.append(sum(item['net_pnl'] for item in others))

        # 색상: 양수는 녹색, 음수는 빨간색
        colors = ['green' if v >= 0 else 'red' for v in values]

        fig = go.Figure(data=[
            go.Bar(
                x=names,
                y=values,
                marker_color=colors,
                text=[f'{v:,.0f}' for v in values],
                textposition='outside'
            )
        ])

        fig.update_layout(
            height=400,
            xaxis_title="종목",
            yaxis_title="손익 (원)",
            yaxis_tickformat=',',
            showlegend=False
        )

        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("해당 연도에 청산된 포지션이 없습니다.")


def render_open_positions_summary(db):
    """Open Position 평가손익 요약 - 계좌 잔고 API 사용"""
    st.markdown("#### 📈 보유 종목 (미실현 손익)")

    # 계좌 잔고 조회 버튼 (kt00005 API 사용)
    if st.button("🔄 계좌 잔고 조회", key="refresh_balance"):
        with st.spinner("계좌 잔고 조회 중..."):
            balance = KiwoomAPI.get_account_balance_detailed()
            if balance:
                st.session_state['account_balance'] = balance
                st.session_state['balance_update_time'] = datetime.now().strftime("%H:%M:%S")
            else:
                st.error("계좌 잔고 조회 실패")

    # 계좌 잔고 데이터가 있으면 표시
    balance = st.session_state.get('account_balance')
    update_time = st.session_state.get('balance_update_time', '-')

    if balance:
        st.caption(f"마지막 업데이트: {update_time}")

        summary = balance.get('summary', {})
        holdings = balance.get('holdings', [])

        # 요약 메트릭
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("보유 종목", f"{len(holdings)}개")
        with col2:
            st.metric("예수금", f"₩{summary.get('deposit', 0):,.0f}")
        with col3:
            st.metric("총 평가금액", f"₩{summary.get('total_eval_amt', 0):,.0f}")
        with col4:
            st.metric(
                "평가손익",
                f"₩{summary.get('total_eval_pnl', 0):,.0f}",
                delta=f"{summary.get('total_pnl_rate', 0):.2f}%"
            )

        # 보유 종목 테이블
        if holdings:
            with st.expander("보유 종목 상세", expanded=False):
                df = pd.DataFrame(holdings)
                df = df.sort_values('eval_pnl', ascending=False)

                display_df = df[[
                    'stock_name', 'qty', 'buy_price', 'current_price',
                    'eval_amt', 'eval_pnl', 'pnl_rate'
                ]].copy()
                display_df.columns = ['종목', '수량', '평단가', '현재가', '평가금액', '평가손익', '수익률(%)']

                st.dataframe(display_df, hide_index=True, use_container_width=True)
    else:
        st.info("'계좌 잔고 조회' 버튼을 클릭하여 실제 보유 종목을 확인하세요.")


def render_cumulative_pnl_tab(pm: PositionManager, year: int):
    """PositionManager 기반 누적 손익 차트"""
    st.markdown(f"### 📉 {year}년 누적 실현손익 (PositionManager)")

    # 손익 계산
    with st.spinner("손익 계산 중..."):
        result = pm.calculate_pnl(year)

    summary = result['summary']
    trades = result['closed_trades']

    if not trades:
        st.info("해당 연도에 청산된 거래가 없습니다.")
        return

    # 요약 메트릭
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("청산 거래", f"{summary['total_trades']}건")
    with col2:
        st.metric("승률", f"{summary['win_rate']:.1f}%")
    with col3:
        st.metric("총 Net P&L", f"₩{summary['total_net_pnl']:,.0f}")
    with col4:
        st.metric("평균 손익률", f"{summary['avg_pnl_ratio']:.2f}%")

    st.markdown("---")

    # 일별 누적 손익 계산
    daily_result = pm.get_daily_pnl(year)
    cumulative = daily_result['cumulative']

    if not cumulative:
        st.warning("일별 손익 데이터가 없습니다.")
        return

    # 날짜 포맷 변환
    def format_date(d):
        if len(d) == 8:
            return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        return d

    dates = [format_date(item['date']) for item in cumulative]
    daily_net = [item['net'] for item in cumulative]
    cumulative_net = [item['cumulative_net'] for item in cumulative]

    # 차트 생성
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.1,
        row_heights=[0.7, 0.3],
        subplot_titles=('누적 손익', '일별 손익')
    )

    # 누적 손익 (위)
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=cumulative_net,
            mode='lines',
            name='누적 Net P&L',
            line=dict(color='blue', width=2),
            fill='tozeroy',
            fillcolor='rgba(0,100,255,0.1)',
            hovertemplate='%{x}<br>누적: ₩%{y:,.0f}<extra></extra>'
        ),
        row=1, col=1
    )

    # 0선 (위)
    fig.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.5, row=1, col=1)

    # 일별 손익 바 차트 (아래)
    colors = ['green' if v >= 0 else 'red' for v in daily_net]
    fig.add_trace(
        go.Bar(
            x=dates,
            y=daily_net,
            name='일별 Net P&L',
            marker_color=colors,
            hovertemplate='%{x}<br>일별: ₩%{y:,.0f}<extra></extra>'
        ),
        row=2, col=1
    )

    fig.update_layout(
        height=600,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hovermode='x unified'
    )

    fig.update_yaxes(tickformat=',', row=1, col=1)
    fig.update_yaxes(tickformat=',', row=2, col=1)

    st.plotly_chart(fig, use_container_width=True)

    # 현금 vs 융자 비교
    st.markdown("---")
    st.markdown("#### 현금 vs 융자 손익")

    col1, col2 = st.columns(2)
    with col1:
        st.metric(
            "현금 거래",
            f"₩{summary['cash_net_pnl']:,.0f}",
            f"{summary['cash_trade_count']}건"
        )
    with col2:
        st.metric(
            "융자 거래",
            f"₩{summary['loan_net_pnl']:,.0f}",
            f"{summary['loan_trade_count']}건"
        )

    # 종목별 손익 기여도
    st.markdown("---")
    st.markdown("#### 종목별 손익 기여도 (Top 15)")

    contribution = pm.get_stock_contribution(year)
    if contribution:
        top_items = contribution[:15]

        names = [item['stock_name'] for item in top_items]
        values = [item['net_pnl'] for item in top_items]
        colors = ['green' if v >= 0 else 'red' for v in values]

        fig2 = go.Figure(data=[
            go.Bar(
                x=names,
                y=values,
                marker_color=colors,
                text=[f'{v:,.0f}' for v in values],
                textposition='outside'
            )
        ])

        fig2.update_layout(
            height=400,
            xaxis_title="종목",
            yaxis_title="손익 (원)",
            yaxis_tickformat=','
        )

        st.plotly_chart(fig2, use_container_width=True)

    # 일별 상세 테이블
    with st.expander("일별 손익 상세", expanded=False):
        daily_data = []
        for item in cumulative:
            daily_data.append({
                '날짜': format_date(item['date']),
                '일별 Gross': item.get('gross', 0),
                '일별 Net': item['net'],
                '누적 Net': item['cumulative_net']
            })

        if daily_data:
            df = pd.DataFrame(daily_data)
            df = df.sort_values('날짜', ascending=False)

            st.dataframe(
                df.style.format({
                    '일별 Gross': '₩{:,.0f}',
                    '일별 Net': '₩{:,.0f}',
                    '누적 Net': '₩{:,.0f}'
                }),
                hide_index=True,
                use_container_width=True
            )


def render_position_ranking_tab(pm: PositionManager, year: int):
    """포지션 순위 탭 - Top/Worst 포지션 표시"""
    st.markdown(f"### 🏆 {year}년 포지션 순위")

    result = pm.calculate_pnl(year)
    closed_positions = result['closed_positions']

    if not closed_positions:
        st.info("해당 연도에 청산된 포지션이 없습니다.")
        return

    # 날짜 포맷 함수
    def format_date(d):
        if d and len(d) == 8:
            return f"{d[4:6]}/{d[6:8]}"
        return d or "-"

    def format_period(first, last):
        return f"{format_date(first)}~{format_date(last)}"

    # 정렬 기준 선택
    col1, col2 = st.columns([1, 3])
    with col1:
        sort_by = st.selectbox(
            "정렬 기준",
            ["순손익 (금액)", "수익률 (%)", "보유기간 (일)"],
            key="ranking_sort"
        )

    # 정렬
    if sort_by == "순손익 (금액)":
        sorted_positions = sorted(closed_positions, key=lambda p: p.total_net_pnl, reverse=True)
    elif sort_by == "수익률 (%)":
        sorted_positions = sorted(closed_positions, key=lambda p: p.pnl_ratio, reverse=True)
    else:  # 보유기간
        sorted_positions = sorted(closed_positions, key=lambda p: p.total_holding_days, reverse=True)

    # Top 10 / Worst 10
    top_tab, worst_tab, all_tab = st.tabs(["🥇 Top 10", "🥉 Worst 10", "📋 전체 목록"])

    # 종목명 포맷 (융자면 (융) 표시)
    def format_name(p):
        if p.position_type == 'LOAN':
            return f"{p.stock_name} (융)"
        return p.stock_name

    with top_tab:
        st.markdown("#### 최고 수익 포지션")
        top_10 = sorted_positions[:10]

        top_data = []
        for i, p in enumerate(top_10, 1):
            top_data.append({
                '순위': i,
                '종목': format_name(p),
                '순손익': p.total_net_pnl,
                '수익률': p.pnl_ratio,
                '보유일': p.total_holding_days,
                '매매기간': format_period(p.first_buy_date, p.last_sell_date)
            })

        if top_data:
            df = pd.DataFrame(top_data)
            st.dataframe(
                df.style.format({
                    '순손익': '₩{:,.0f}',
                    '수익률': '{:.1f}%'
                }),
                hide_index=True,
                use_container_width=True
            )

    with worst_tab:
        st.markdown("#### 최대 손실 포지션")
        worst_10 = sorted_positions[-10:][::-1]

        worst_data = []
        for i, p in enumerate(worst_10, 1):
            worst_data.append({
                '순위': i,
                '종목': format_name(p),
                '순손익': p.total_net_pnl,
                '수익률': p.pnl_ratio,
                '보유일': p.total_holding_days,
                '매매기간': format_period(p.first_buy_date, p.last_sell_date)
            })

        if worst_data:
            df = pd.DataFrame(worst_data)
            st.dataframe(
                df.style.format({
                    '순손익': '₩{:,.0f}',
                    '수익률': '{:.1f}%'
                }),
                hide_index=True,
                use_container_width=True
            )

    with all_tab:
        st.markdown("#### 전체 청산 포지션")

        # 필터 옵션
        filter_col1, filter_col2 = st.columns(2)
        with filter_col1:
            filter_type = st.selectbox(
                "포지션 유형",
                ["전체", "현금 (CASH)", "융자 (LOAN)"],
                key="ranking_filter_type"
            )
        with filter_col2:
            filter_result = st.selectbox(
                "손익 결과",
                ["전체", "수익만", "손실만"],
                key="ranking_filter_result"
            )

        # 필터 적용
        filtered = sorted_positions
        if filter_type == "현금 (CASH)":
            filtered = [p for p in filtered if p.position_type == 'CASH']
        elif filter_type == "융자 (LOAN)":
            filtered = [p for p in filtered if p.position_type == 'LOAN']

        if filter_result == "수익만":
            filtered = [p for p in filtered if p.total_net_pnl > 0]
        elif filter_result == "손실만":
            filtered = [p for p in filtered if p.total_net_pnl < 0]

        st.caption(f"총 {len(filtered)}건")

        all_data = []
        for i, p in enumerate(filtered, 1):
            all_data.append({
                '순위': i,
                '종목': format_name(p),
                '순손익': p.total_net_pnl,
                '수익률': p.pnl_ratio,
                '보유일': p.total_holding_days,
                '매매기간': format_period(p.first_buy_date, p.last_sell_date)
            })

        if all_data:
            df = pd.DataFrame(all_data)
            st.dataframe(
                df.style.format({
                    '순손익': '₩{:,.0f}',
                    '수익률': '{:.1f}%'
                }),
                hide_index=True,
                use_container_width=True,
                height=500
            )


def render_trade_details_tab(pm: PositionManager, year: int):
    """종목별 포지션 손익 및 일별 실현손익 상세"""
    st.markdown(f"### 📋 {year}년 종목별/일별 실현손익 상세")

    result = pm.calculate_pnl(year)
    trades = result['closed_trades']

    if not trades:
        st.info("해당 연도에 청산된 거래가 없습니다.")
        return

    # 탭으로 분리
    detail_tab1, detail_tab2 = st.tabs(["📈 종목별 손익", "📅 일별 실현손익"])

    with detail_tab1:
        render_stock_pnl_detail(trades, year)

    with detail_tab2:
        render_daily_pnl_detail(trades, year)


def render_stock_pnl_detail(trades, year):
    """종목별 손익 상세"""
    st.markdown("#### 종목별 실현손익")

    # 종목별 집계
    stock_summary = {}
    for t in trades:
        key = t.stock_name
        if key not in stock_summary:
            stock_summary[key] = {
                'stock_name': t.stock_name,
                'trade_count': 0,
                'total_qty': 0,
                'total_buy_amt': 0,
                'total_sell_amt': 0,
                'total_gross_pnl': 0,
                'total_interest': 0,
                'total_net_pnl': 0,
                'position_type': set()
            }
        stock_summary[key]['trade_count'] += 1
        stock_summary[key]['total_qty'] += t.sell_qty
        stock_summary[key]['total_buy_amt'] += t.cost_basis
        stock_summary[key]['total_sell_amt'] += t.sell_amount
        stock_summary[key]['total_gross_pnl'] += t.gross_pnl
        stock_summary[key]['total_interest'] += t.interest_cost
        stock_summary[key]['total_net_pnl'] += t.net_pnl
        stock_summary[key]['position_type'].add(t.position_type)

    # 정렬 옵션
    sort_option = st.selectbox(
        "정렬 기준",
        ["손익 (높은순)", "손익 (낮은순)", "거래횟수", "종목명"],
        key="stock_sort"
    )

    stock_list = list(stock_summary.values())
    if sort_option == "손익 (높은순)":
        stock_list.sort(key=lambda x: x['total_net_pnl'], reverse=True)
    elif sort_option == "손익 (낮은순)":
        stock_list.sort(key=lambda x: x['total_net_pnl'])
    elif sort_option == "거래횟수":
        stock_list.sort(key=lambda x: x['trade_count'], reverse=True)
    else:
        stock_list.sort(key=lambda x: x['stock_name'])

    # 테이블 데이터 준비
    table_data = []
    for s in stock_list:
        pnl_ratio = (s['total_net_pnl'] / s['total_buy_amt'] * 100) if s['total_buy_amt'] > 0 else 0
        pos_types = '/'.join(s['position_type'])
        table_data.append({
            '종목': s['stock_name'],
            '유형': pos_types,
            '거래수': s['trade_count'],
            '총수량': s['total_qty'],
            '매수금액': s['total_buy_amt'],
            '매도금액': s['total_sell_amt'],
            'Gross P&L': s['total_gross_pnl'],
            '이자': s['total_interest'],
            'Net P&L': s['total_net_pnl'],
            '손익률': pnl_ratio
        })

    df = pd.DataFrame(table_data)

    # 스타일링
    def color_pnl(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return 'color: green'
            elif val < 0:
                return 'color: red'
        return ''

    st.dataframe(
        df.style.format({
            '총수량': '{:,.0f}',
            '매수금액': '₩{:,.0f}',
            '매도금액': '₩{:,.0f}',
            'Gross P&L': '₩{:,.0f}',
            '이자': '₩{:,.0f}',
            'Net P&L': '₩{:,.0f}',
            '손익률': '{:+.2f}%'
        }).applymap(color_pnl, subset=['Net P&L', '손익률']),
        hide_index=True,
        use_container_width=True,
        height=600
    )

    # 요약 통계
    st.markdown("---")
    total_net = sum(s['total_net_pnl'] for s in stock_list)
    win_stocks = len([s for s in stock_list if s['total_net_pnl'] > 0])
    loss_stocks = len([s for s in stock_list if s['total_net_pnl'] <= 0])

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("총 종목 수", f"{len(stock_list)}개")
    with col2:
        st.metric("수익 종목", f"{win_stocks}개")
    with col3:
        st.metric("손실 종목", f"{loss_stocks}개")
    with col4:
        st.metric("총 Net P&L", f"₩{total_net:,.0f}")


def render_daily_pnl_detail(trades, year):
    """일별 실현손익 상세"""
    st.markdown("#### 일별 실현손익 상세")

    # 일별 집계
    daily_summary = {}
    for t in trades:
        date = t.sell_date
        if date not in daily_summary:
            daily_summary[date] = {
                'date': date,
                'trades': [],
                'total_gross': 0,
                'total_interest': 0,
                'total_net': 0
            }
        daily_summary[date]['trades'].append(t)
        daily_summary[date]['total_gross'] += t.gross_pnl
        daily_summary[date]['total_interest'] += t.interest_cost
        daily_summary[date]['total_net'] += t.net_pnl

    # 날짜순 정렬
    dates = sorted(daily_summary.keys(), reverse=True)

    # 날짜 선택
    date_options = ["전체"] + [f"{d[:4]}-{d[4:6]}-{d[6:8]}" for d in dates]
    selected_date = st.selectbox("날짜 선택", date_options, key="date_select")

    if selected_date == "전체":
        # 일별 요약 테이블
        table_data = []
        for d in dates:
            summary = daily_summary[d]
            formatted_date = f"{d[:4]}-{d[4:6]}-{d[6:8]}"
            trade_count = len(summary['trades'])
            stocks = set(t.stock_name for t in summary['trades'])
            table_data.append({
                '날짜': formatted_date,
                '거래수': trade_count,
                '종목수': len(stocks),
                '종목': ', '.join(list(stocks)[:3]) + ('...' if len(stocks) > 3 else ''),
                'Gross P&L': summary['total_gross'],
                '이자': summary['total_interest'],
                'Net P&L': summary['total_net']
            })

        df = pd.DataFrame(table_data)

        def color_pnl(val):
            if isinstance(val, (int, float)):
                if val > 0:
                    return 'color: green'
                elif val < 0:
                    return 'color: red'
            return ''

        st.dataframe(
            df.style.format({
                'Gross P&L': '₩{:,.0f}',
                '이자': '₩{:,.0f}',
                'Net P&L': '₩{:,.0f}'
            }).applymap(color_pnl, subset=['Net P&L']),
            hide_index=True,
            use_container_width=True,
            height=500
        )
    else:
        # 특정 날짜 상세
        raw_date = selected_date.replace("-", "")
        if raw_date in daily_summary:
            summary = daily_summary[raw_date]
            trades_on_date = summary['trades']

            st.markdown(f"**{selected_date} 거래 상세** ({len(trades_on_date)}건)")

            table_data = []
            for t in trades_on_date:
                pnl_ratio = (t.net_pnl / t.cost_basis * 100) if t.cost_basis > 0 else 0
                table_data.append({
                    '종목': t.stock_name,
                    '유형': t.position_type,
                    '수량': t.sell_qty,
                    '평균매수가': t.avg_buy_price,
                    '매도가': t.sell_price,
                    '매수금액': t.cost_basis,
                    '매도금액': t.sell_amount,
                    'Gross P&L': t.gross_pnl,
                    '이자': t.interest_cost,
                    'Net P&L': t.net_pnl,
                    '손익률': pnl_ratio
                })

            df = pd.DataFrame(table_data)

            def color_pnl(val):
                if isinstance(val, (int, float)):
                    if val > 0:
                        return 'color: green'
                    elif val < 0:
                        return 'color: red'
                return ''

            st.dataframe(
                df.style.format({
                    '수량': '{:,.0f}',
                    '평균매수가': '₩{:,.0f}',
                    '매도가': '₩{:,.0f}',
                    '매수금액': '₩{:,.0f}',
                    '매도금액': '₩{:,.0f}',
                    'Gross P&L': '₩{:,.0f}',
                    '이자': '₩{:,.0f}',
                    'Net P&L': '₩{:,.0f}',
                    '손익률': '{:+.2f}%'
                }).applymap(color_pnl, subset=['Net P&L', '손익률']),
                hide_index=True,
                use_container_width=True
            )

            # 일별 합계
            st.markdown("---")
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Gross P&L", f"₩{summary['total_gross']:,.0f}")
            with col2:
                st.metric("이자비용", f"₩{summary['total_interest']:,.0f}")
            with col3:
                st.metric("Net P&L", f"₩{summary['total_net']:,.0f}")


def render_position_details(analyzer, year):
    """서브탭 3: 개별 포지션 상세"""
    st.markdown(f"### 📝 {year}년 Position Details")

    positions = analyzer.get_all_positions(year)

    if not positions:
        st.info("해당 연도에 포지션이 없습니다.")
        return

    # 필터 옵션
    col1, col2, col3 = st.columns(3)

    with col1:
        status_filter = st.selectbox("Status", ["All", "CLOSED", "OPEN"])

    with col2:
        # 종목 필터
        all_stocks = ["All"] + sorted(set(p['stock_name'] for p in positions if p['stock_name']))
        stock_filter = st.selectbox("Stock", all_stocks)

    with col3:
        # 정렬 기준
        sort_by = st.selectbox("Sort by", ["매도일", "P&L", "P&L %"])

    # 필터 적용
    filtered = positions.copy()

    if status_filter != "All":
        filtered = [p for p in filtered if p['status'] == status_filter]

    if stock_filter != "All":
        filtered = [p for p in filtered if p['stock_name'] == stock_filter]

    # 정렬
    if sort_by == "매도일":
        filtered.sort(key=lambda x: x['sell_date'] or x['buy_date'] or '', reverse=True)
    elif sort_by == "P&L":
        filtered.sort(key=lambda x: x['realized_pnl'], reverse=True)
    elif sort_by == "P&L %":
        filtered.sort(key=lambda x: x['pnl_pct'], reverse=True)

    # 테이블 표시
    if filtered:
        display_data = []
        for p in filtered:
            display_data.append({
                'Status': p['status'],
                'Stock': p['stock_name'],
                '매수일': p['buy_date'],
                '매도일': p['sell_date'] or '-',
                '수량': p['qty'],
                '평균매수가': p['avg_buy_price'],
                '매도가': p['sell_price'] if p['sell_price'] else '-',
                'P&L': p['realized_pnl'],
                'P&L %': p['pnl_pct'],
                '융자': '✓' if p.get('is_loan') else ''
            })

        df = pd.DataFrame(display_data)

        # 스타일링
        def color_pnl(val):
            if isinstance(val, (int, float)):
                color = 'green' if val > 0 else 'red' if val < 0 else 'gray'
                return f'color: {color}'
            return ''

        styled_df = df.style.map(color_pnl, subset=['P&L', 'P&L %'])
        styled_df = styled_df.format({
            '수량': '{:,.0f}',
            '평균매수가': '₩{:,.0f}',
            '매도가': lambda x: f'₩{x:,.0f}' if isinstance(x, (int, float)) else x,
            'P&L': '₩{:,.0f}',
            'P&L %': '{:.2f}%'
        })

        st.dataframe(styled_df, hide_index=True, use_container_width=True)

        # 요약 통계
        st.markdown("---")
        st.markdown("### Summary (Filtered)")

        closed_positions = [p for p in filtered if p['status'] == 'CLOSED']
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Positions", len(filtered))

        with col2:
            win_count = len([p for p in closed_positions if p['realized_pnl'] > 0])
            total_closed = len(closed_positions)
            win_rate = (win_count / total_closed * 100) if total_closed > 0 else 0
            st.metric("Win Rate", f"{win_rate:.1f}%")

        with col3:
            total_pnl = sum(p['realized_pnl'] for p in closed_positions)
            st.metric("Total P&L", f"₩{total_pnl:,.0f}")
    else:
        st.info("조건에 맞는 포지션이 없습니다.")


def render_expense_analysis(analyzer, year):
    """서브탭 4: 비용 분석"""
    st.markdown(f"### 💰 {year}년 Expense Analysis")

    expense_summary = analyzer.get_expense_summary(year)

    if not expense_summary['by_remark']:
        st.info("해당 연도에 비용 기록이 없습니다.")
        return

    # 총 비용 메트릭
    col1, col2 = st.columns(2)

    with col1:
        st.metric(
            "총 이자비용",
            f"₩{expense_summary['total_interest']:,.0f}",
            help="융자이자 등 비용 합계"
        )

    with col2:
        st.metric(
            "총 비용 건수",
            f"{expense_summary['total_records']}건"
        )

    st.markdown("---")

    # 월별 이자비용 차트
    st.markdown("#### 월별 이자비용")

    if expense_summary['by_month']:
        months = sorted(expense_summary['by_month'].keys())
        values = [expense_summary['by_month'][m] for m in months]

        # 월 포맷 변환
        month_labels = [f"{m[:4]}-{m[4:]}" for m in months]

        fig = go.Figure(data=[
            go.Bar(
                x=month_labels,
                y=values,
                marker_color='red',
                text=[f'{v:,.0f}' for v in values],
                textposition='outside'
            )
        ])

        fig.update_layout(
            height=350,
            xaxis_title="월",
            yaxis_title="이자비용 (원)",
            yaxis_tickformat=','
        )

        st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    # 적요별 비용
    st.markdown("#### 적요별 비용 상세")

    expense_data = []
    for remark, data in expense_summary['by_remark'].items():
        expense_data.append({
            '적요': remark,
            '건수': data['count'],
            '이자비용': data['interest'],
            '정산금액': data['settle']
        })

    if expense_data:
        df = pd.DataFrame(expense_data)
        df = df.sort_values('이자비용', ascending=False)

        st.dataframe(
            df.style.format({
                '건수': '{:,}',
                '이자비용': '₩{:,.0f}',
                '정산금액': '₩{:,.0f}'
            }),
            hide_index=True,
            use_container_width=True
        )


def render_realized_pnl_comparison(pm: PositionManager, year: int):
    """실현손익 비교 탭 - 구간별/종목별 필터로 실제 계좌와 비교"""
    st.markdown(f"### 🔍 {year}년 실현손익 비교")
    st.caption("실제 계좌의 실현손익과 비교하여 검증할 수 있습니다.")

    # 손익 계산
    with st.spinner("손익 데이터 로딩 중..."):
        result = pm.calculate_pnl(year)

    trades = result['closed_trades']

    if not trades:
        st.info("해당 연도에 청산된 거래가 없습니다.")
        return

    # 날짜 범위 추출
    all_dates = sorted(set(t.sell_date for t in trades))
    if not all_dates:
        st.info("거래 데이터가 없습니다.")
        return

    # 날짜 형식 변환 함수
    def to_date(d: str) -> date:
        return datetime.strptime(d, "%Y%m%d").date()

    def from_date(d: date) -> str:
        return d.strftime("%Y%m%d")

    min_date = to_date(all_dates[0])
    max_date = to_date(all_dates[-1])

    # ========== 필터 섹션 ==========
    st.markdown("#### 📅 필터 설정")

    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        # 기간 프리셋
        period_presets = ["전체 기간", "이번 달", "지난 달", "최근 3개월", "직접 선택"]
        selected_preset = st.selectbox("기간 선택", period_presets, key="pnl_period_preset")

    # 프리셋에 따른 날짜 범위 계산
    today = datetime.now().date()
    if selected_preset == "전체 기간":
        filter_start = min_date
        filter_end = max_date
    elif selected_preset == "이번 달":
        filter_start = date(today.year, today.month, 1)
        filter_end = today
    elif selected_preset == "지난 달":
        if today.month == 1:
            filter_start = date(today.year - 1, 12, 1)
            filter_end = date(today.year - 1, 12, 31)
        else:
            filter_start = date(today.year, today.month - 1, 1)
            last_day = (date(today.year, today.month, 1) - timedelta(days=1)).day
            filter_end = date(today.year, today.month - 1, last_day)
    elif selected_preset == "최근 3개월":
        filter_start = today - timedelta(days=90)
        filter_end = today
    else:
        filter_start = min_date
        filter_end = max_date

    with col2:
        # 시작일
        start_date_input = st.date_input(
            "시작일",
            value=filter_start,
            min_value=min_date,
            max_value=max_date,
            key="pnl_start_date"
        )

    with col3:
        # 종료일
        end_date_input = st.date_input(
            "종료일",
            value=filter_end,
            min_value=min_date,
            max_value=max_date,
            key="pnl_end_date"
        )

    # 종목 필터
    all_stocks = sorted(set((t.stock_code, t.stock_name) for t in trades), key=lambda x: x[1])
    stock_options = ["전체 종목"] + [f"{name} ({code})" for code, name in all_stocks]

    col4, col5 = st.columns([1, 1])
    with col4:
        selected_stock = st.selectbox("종목 선택", stock_options, key="pnl_stock_filter")

    with col5:
        # 포지션 유형 필터
        position_types = ["전체", "현금 (CASH)", "융자 (LOAN)"]
        selected_type = st.selectbox("포지션 유형", position_types, key="pnl_type_filter")

    # ========== 필터 적용 ==========
    start_str = from_date(start_date_input)
    end_str = from_date(end_date_input)

    filtered_trades = [
        t for t in trades
        if start_str <= t.sell_date <= end_str
    ]

    # 종목 필터
    if selected_stock != "전체 종목":
        # "종목명 (코드)" 형식에서 코드 추출
        stock_code = selected_stock.split("(")[-1].replace(")", "").strip()
        filtered_trades = [t for t in filtered_trades if t.stock_code == stock_code]

    # 포지션 유형 필터
    if selected_type == "현금 (CASH)":
        filtered_trades = [t for t in filtered_trades if t.position_type == 'CASH']
    elif selected_type == "융자 (LOAN)":
        filtered_trades = [t for t in filtered_trades if t.position_type == 'LOAN']

    st.markdown("---")

    # ========== 요약 메트릭 ==========
    st.markdown("#### 📊 실현손익 요약")

    if not filtered_trades:
        st.warning("선택한 조건에 해당하는 거래가 없습니다.")
        return

    # 합계 계산
    total_gross = sum(t.gross_pnl for t in filtered_trades)
    total_interest = sum(t.interest_cost for t in filtered_trades)
    total_net = sum(t.net_pnl for t in filtered_trades)
    total_cost_basis = sum(t.cost_basis for t in filtered_trades)
    total_sell_amt = sum(t.sell_amount for t in filtered_trades)
    trade_count = len(filtered_trades)
    win_count = len([t for t in filtered_trades if t.net_pnl > 0])

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("거래 건수", f"{trade_count}건")
    with col2:
        st.metric("승률", f"{(win_count / trade_count * 100):.1f}%" if trade_count > 0 else "0%")
    with col3:
        st.metric(
            "총 매매손익 (Gross)",
            f"₩{total_gross:,.0f}",
            help="수수료/세금 차감 후 매매 손익"
        )
    with col4:
        st.metric(
            "순손익 (Net)",
            f"₩{total_net:,.0f}",
            delta=f"이자: -₩{total_interest:,.0f}" if total_interest > 0 else None,
            help="매매손익 - 이자비용"
        )

    # 추가 메트릭
    col5, col6, col7, col8 = st.columns(4)
    with col5:
        st.metric("총 매수금액", f"₩{total_cost_basis:,.0f}")
    with col6:
        st.metric("총 매도금액", f"₩{total_sell_amt:,.0f}")
    with col7:
        avg_pnl_ratio = (total_net / total_cost_basis * 100) if total_cost_basis > 0 else 0
        st.metric("평균 손익률", f"{avg_pnl_ratio:+.2f}%")
    with col8:
        st.metric("이자비용 합계", f"₩{total_interest:,.0f}")

    st.markdown("---")

    # ========== 상세 테이블 섹션 ==========
    detail_view = st.radio(
        "상세 보기",
        ["일별 집계", "종목별 집계", "거래 상세"],
        horizontal=True,
        key="pnl_detail_view"
    )

    if detail_view == "일별 집계":
        render_daily_summary_table(filtered_trades)
    elif detail_view == "종목별 집계":
        render_stock_summary_table(filtered_trades)
    else:
        render_trade_detail_table(filtered_trades)

    # ========== 검증 도우미 ==========
    st.markdown("---")
    st.markdown("#### 🔎 계좌 검증 도우미")
    st.caption("실제 증권사 계좌의 실현손익과 비교하세요.")

    with st.expander("검증 방법 안내", expanded=False):
        st.markdown("""
        **키움증권 실현손익 확인 방법:**
        1. HTS/MTS > 계좌 > 실현손익 조회
        2. 동일한 기간/종목 설정 후 비교

        **주의사항:**
        - 이자비용 포함 여부 확인 (증권사는 보통 미포함)
        - 체결일 vs 결제일 차이 (T+2)
        - 융자거래의 경우 상환일 기준
        """)

    # 복사용 요약 텍스트
    summary_text = f"""
[실현손익 요약]
기간: {start_date_input.strftime('%Y-%m-%d')} ~ {end_date_input.strftime('%Y-%m-%d')}
종목: {selected_stock}
포지션: {selected_type}

거래 건수: {trade_count}건
총 매매손익(Gross): ₩{total_gross:,.0f}
이자비용: ₩{total_interest:,.0f}
순손익(Net): ₩{total_net:,.0f}
"""
    st.text_area("검증용 요약 (복사하여 비교)", summary_text, height=200, key="pnl_summary_copy")


def render_daily_summary_table(trades):
    """일별 집계 테이블"""
    st.markdown("##### 일별 실현손익")

    daily_data = {}
    for t in trades:
        date = t.sell_date
        if date not in daily_data:
            daily_data[date] = {
                'date': date,
                'count': 0,
                'gross': 0,
                'interest': 0,
                'net': 0,
                'stocks': set()
            }
        daily_data[date]['count'] += 1
        daily_data[date]['gross'] += t.gross_pnl
        daily_data[date]['interest'] += t.interest_cost
        daily_data[date]['net'] += t.net_pnl
        daily_data[date]['stocks'].add(t.stock_name)

    # 테이블 데이터
    table_data = []
    for date in sorted(daily_data.keys(), reverse=True):
        d = daily_data[date]
        formatted_date = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
        table_data.append({
            '날짜': formatted_date,
            '거래수': d['count'],
            '종목': ', '.join(list(d['stocks'])[:3]) + ('...' if len(d['stocks']) > 3 else ''),
            'Gross P&L': d['gross'],
            '이자': d['interest'],
            'Net P&L': d['net']
        })

    df = pd.DataFrame(table_data)

    def color_pnl(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return 'color: green'
            elif val < 0:
                return 'color: red'
        return ''

    st.dataframe(
        df.style.format({
            'Gross P&L': '₩{:,.0f}',
            '이자': '₩{:,.0f}',
            'Net P&L': '₩{:,.0f}'
        }).applymap(color_pnl, subset=['Net P&L']),
        hide_index=True,
        use_container_width=True,
        height=400
    )

    # 합계 표시
    total_gross = sum(d['gross'] for d in daily_data.values())
    total_interest = sum(d['interest'] for d in daily_data.values())
    total_net = sum(d['net'] for d in daily_data.values())

    st.markdown(f"**합계:** Gross ₩{total_gross:,.0f} | 이자 ₩{total_interest:,.0f} | Net ₩{total_net:,.0f}")


def render_stock_summary_table(trades):
    """종목별 집계 테이블"""
    st.markdown("##### 종목별 실현손익")

    stock_data = {}
    for t in trades:
        key = t.stock_code
        if key not in stock_data:
            stock_data[key] = {
                'stock_name': t.stock_name,
                'count': 0,
                'qty': 0,
                'buy_amt': 0,
                'sell_amt': 0,
                'gross': 0,
                'interest': 0,
                'net': 0
            }
        stock_data[key]['count'] += 1
        stock_data[key]['qty'] += t.sell_qty
        stock_data[key]['buy_amt'] += t.cost_basis
        stock_data[key]['sell_amt'] += t.sell_amount
        stock_data[key]['gross'] += t.gross_pnl
        stock_data[key]['interest'] += t.interest_cost
        stock_data[key]['net'] += t.net_pnl

    # 정렬 옵션
    sort_by = st.selectbox(
        "정렬",
        ["손익 (높은순)", "손익 (낮은순)", "거래횟수", "종목명"],
        key="stock_sort_compare"
    )

    stock_list = list(stock_data.items())
    if sort_by == "손익 (높은순)":
        stock_list.sort(key=lambda x: x[1]['net'], reverse=True)
    elif sort_by == "손익 (낮은순)":
        stock_list.sort(key=lambda x: x[1]['net'])
    elif sort_by == "거래횟수":
        stock_list.sort(key=lambda x: x[1]['count'], reverse=True)
    else:
        stock_list.sort(key=lambda x: x[1]['stock_name'])

    # 테이블 데이터
    table_data = []
    for code, s in stock_list:
        pnl_ratio = (s['net'] / s['buy_amt'] * 100) if s['buy_amt'] > 0 else 0
        table_data.append({
            '종목': s['stock_name'],
            '거래수': s['count'],
            '총수량': s['qty'],
            '매수금액': s['buy_amt'],
            '매도금액': s['sell_amt'],
            'Gross P&L': s['gross'],
            '이자': s['interest'],
            'Net P&L': s['net'],
            '손익률': pnl_ratio
        })

    df = pd.DataFrame(table_data)

    def color_pnl(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return 'color: green'
            elif val < 0:
                return 'color: red'
        return ''

    st.dataframe(
        df.style.format({
            '총수량': '{:,.0f}',
            '매수금액': '₩{:,.0f}',
            '매도금액': '₩{:,.0f}',
            'Gross P&L': '₩{:,.0f}',
            '이자': '₩{:,.0f}',
            'Net P&L': '₩{:,.0f}',
            '손익률': '{:+.2f}%'
        }).applymap(color_pnl, subset=['Net P&L', '손익률']),
        hide_index=True,
        use_container_width=True,
        height=400
    )

    # 합계
    total_gross = sum(s['gross'] for _, s in stock_list)
    total_interest = sum(s['interest'] for _, s in stock_list)
    total_net = sum(s['net'] for _, s in stock_list)

    st.markdown(f"**합계:** Gross ₩{total_gross:,.0f} | 이자 ₩{total_interest:,.0f} | Net ₩{total_net:,.0f}")


def render_trade_detail_table(trades):
    """거래 상세 테이블"""
    st.markdown("##### 거래 상세")

    # 정렬 옵션
    sort_by = st.selectbox(
        "정렬",
        ["매도일 (최신순)", "매도일 (오래된순)", "손익 (높은순)", "손익 (낮은순)"],
        key="trade_sort_compare"
    )

    sorted_trades = list(trades)
    if sort_by == "매도일 (최신순)":
        sorted_trades.sort(key=lambda x: x.sell_date, reverse=True)
    elif sort_by == "매도일 (오래된순)":
        sorted_trades.sort(key=lambda x: x.sell_date)
    elif sort_by == "손익 (높은순)":
        sorted_trades.sort(key=lambda x: x.net_pnl, reverse=True)
    else:
        sorted_trades.sort(key=lambda x: x.net_pnl)

    table_data = []
    for t in sorted_trades:
        formatted_sell_date = f"{t.sell_date[:4]}-{t.sell_date[4:6]}-{t.sell_date[6:8]}"
        pnl_ratio = (t.net_pnl / t.cost_basis * 100) if t.cost_basis > 0 else 0
        table_data.append({
            '매도일': formatted_sell_date,
            '종목': t.stock_name,
            '유형': t.position_type,
            '수량': t.sell_qty,
            '평균매수가': t.avg_buy_price,
            '매도가': t.sell_price,
            '매수금액': t.cost_basis,
            '매도금액': t.sell_amount,
            'Gross P&L': t.gross_pnl,
            '이자': t.interest_cost,
            'Net P&L': t.net_pnl,
            '손익률': pnl_ratio,
            '보유일': t.holding_days
        })

    df = pd.DataFrame(table_data)

    def color_pnl(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return 'color: green'
            elif val < 0:
                return 'color: red'
        return ''

    st.dataframe(
        df.style.format({
            '수량': '{:,.0f}',
            '평균매수가': '₩{:,.0f}',
            '매도가': '₩{:,.0f}',
            '매수금액': '₩{:,.0f}',
            '매도금액': '₩{:,.0f}',
            'Gross P&L': '₩{:,.0f}',
            '이자': '₩{:,.0f}',
            'Net P&L': '₩{:,.0f}',
            '손익률': '{:+.2f}%'
        }).applymap(color_pnl, subset=['Net P&L', '손익률']),
        hide_index=True,
        use_container_width=True,
        height=500
    )

    # 합계
    total_gross = sum(t.gross_pnl for t in sorted_trades)
    total_interest = sum(t.interest_cost for t in sorted_trades)
    total_net = sum(t.net_pnl for t in sorted_trades)

    st.markdown(f"**합계:** Gross ₩{total_gross:,.0f} | 이자 ₩{total_interest:,.0f} | Net ₩{total_net:,.0f}")
