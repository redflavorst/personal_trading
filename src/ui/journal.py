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
    sub_tab1, sub_tab2, sub_tab3, sub_tab4, sub_tab5, sub_tab6 = st.tabs([
        "📊 Overview",
        "📈 Equity Curve",
        "📉 누적손익",
        "📋 종목별/일별 상세",
        "📝 Position Details",
        "💰 Expense Analysis"
    ])

    with sub_tab1:
        render_statistics_overview(analyzer, selected_year, db, pm)

    with sub_tab2:
        render_equity_curve_tab(analyzer, selected_year)

    with sub_tab3:
        render_cumulative_pnl_tab(pm, selected_year)

    with sub_tab4:
        render_trade_details_tab(pm, selected_year)

    with sub_tab5:
        render_position_details(analyzer, selected_year)

    with sub_tab6:
        render_expense_analysis(analyzer, selected_year)


def render_statistics_overview(analyzer, year, db, pm):
    """서브탭 1: 전체 통계 Overview"""
    st.markdown(f"### 📊 {year}년 Trading Performance")

    # 손익 데이터 계산 (PositionManager 사용)
    pm_result = pm.calculate_pnl(year)
    pm_summary = pm_result['summary']

    # 기존 analyzer도 일부 사용 (호환성)
    result = analyzer.get_realized_pnl_by_year(year)
    summary = result['summary']

    # 보유 종목 (미실현 손익) 섹션
    render_open_positions_summary(analyzer, db)
    st.markdown("---")

    # 1. Performance Summary (주요 지표)
    st.markdown("#### Performance Summary (Realized)")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "청산 포지션",
            f"{summary['total_positions']}건",
            help="해당 연도에 매도 완료된 포지션 수"
        )

    with col2:
        st.metric(
            "승률",
            f"{summary['win_rate']:.1f}%",
            help=f"승: {summary['win_count']}건 / 패: {summary['loss_count']}건"
        )

    with col3:
        # 손익비 계산
        rr_ratio = abs(summary['avg_win'] / summary['avg_loss']) if summary['avg_loss'] != 0 else 0
        st.metric(
            "평균 손익비",
            f"{rr_ratio:.2f}",
            help=f"평균 수익: {summary['avg_win']:,.0f}원 / 평균 손실: {summary['avg_loss']:,.0f}원"
        )

    with col4:
        # Profit Factor
        total_win = summary['avg_win'] * summary['win_count']
        total_loss = abs(summary['avg_loss'] * summary['loss_count'])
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
            f"₩{summary['total_gross_pnl']:,.0f}",
            help="수수료/세금 차감 후 순수 매매 손익"
        )

    with col2:
        st.metric(
            "총 비용 (이자 등)",
            f"₩{summary['total_expense']:,.0f}",
            delta=f"-{summary['total_expense']:,.0f}",
            delta_color="inverse",
            help="융자이자, 수수료 등 비용 합계"
        )

    with col3:
        pnl_color = "normal" if summary['total_net_pnl'] >= 0 else "inverse"
        st.metric(
            "순손익 (Net P&L)",
            f"₩{summary['total_net_pnl']:,.0f}",
            help="매매손익 - 비용"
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


def render_open_positions_summary(analyzer, db):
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


def render_equity_curve_tab(analyzer, year):
    """서브탭 2: Equity Curve (누적 손익 곡선)"""
    st.markdown(f"### 📈 {year}년 Equity Curve")

    result = analyzer.get_realized_pnl_by_year(year)

    if not result['cumulative_net']:
        st.info("해당 연도에 청산된 포지션이 없습니다.")
        return

    # 날짜 포맷 변환
    def format_date(d):
        if len(d) == 8:
            return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        return d

    dates = [format_date(d) for d, _ in result['cumulative_net']]
    gross_values = [v for _, v in result['cumulative_gross']]
    net_values = [v for _, v in result['cumulative_net']]

    # Plotly 차트
    fig = go.Figure()

    # Gross P&L (매매손익)
    fig.add_trace(go.Scatter(
        x=dates,
        y=gross_values,
        mode='lines',
        name='매매손익 (Gross)',
        line=dict(color='blue', width=2),
        hovertemplate='%{x}<br>Gross: ₩%{y:,.0f}<extra></extra>'
    ))

    # Net P&L (순손익)
    fig.add_trace(go.Scatter(
        x=dates,
        y=net_values,
        mode='lines',
        name='순손익 (Net)',
        line=dict(color='green', width=2),
        hovertemplate='%{x}<br>Net: ₩%{y:,.0f}<extra></extra>'
    ))

    # 0선
    fig.add_hline(y=0, line_dash="dash", line_color="gray", opacity=0.5)

    fig.update_layout(
        height=500,
        xaxis_title="날짜",
        yaxis_title="누적 손익 (원)",
        yaxis_tickformat=',',
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ),
        hovermode='x unified'
    )

    st.plotly_chart(fig, use_container_width=True)

    # 일별 손익 테이블
    with st.expander("일별 손익 상세", expanded=False):
        daily_data = []
        for dt in sorted(result['daily_pnl'].keys()):
            gross = result['daily_pnl'].get(dt, 0)
            expense = result['daily_expense'].get(dt, 0)
            net = result['daily_net_pnl'].get(dt, 0)
            daily_data.append({
                '날짜': format_date(dt),
                '매매손익': gross,
                '비용': expense,
                '순손익': net
            })

        if daily_data:
            df = pd.DataFrame(daily_data)
            df = df.sort_values('날짜', ascending=False)

            st.dataframe(
                df.style.format({
                    '매매손익': '₩{:,.0f}',
                    '비용': '₩{:,.0f}',
                    '순손익': '₩{:,.0f}'
                }),
                hide_index=True,
                use_container_width=True
            )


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
