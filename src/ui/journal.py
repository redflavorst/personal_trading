import streamlit as st
import pandas as pd
from src.api.get_daily import KiwoomAPI
from src.logic.trade_grouper import TradeGrouper
from src.logic.trade_stats import TradeStats
from src.ui.charts import (
    render_equity_curve,
    render_win_loss_histogram,
    render_stock_contribution
)
from datetime import datetime, timedelta
import plotly.graph_objects as go


def render_journal(db):
    st.subheader("Trading Journal")

    # Fetch all trades with legacy format for compatibility with TradeGrouper
    # only_filled=True: 체결된 거래만 가져오기 (trde_qty_jwa_cnt > 0)
    trades = db.get_trade_executions(legacy_format=True, only_filled=True)

    if not trades:
        st.info("No trades recorded yet.")
        return

    # Group trades into positions
    trades_df = pd.DataFrame(trades)
    positions = TradeGrouper.group_by_position(trades_df)

    if not positions:
        st.info("No positions found.")
        return

    # 서브탭 생성
    sub_tab1, sub_tab2, sub_tab3 = st.tabs([
        "📊 Overview",
        "📝 Position Details",
        "📋 Trade List"
    ])

    with sub_tab1:
        render_statistics_overview(positions)

    with sub_tab2:
        render_position_details(positions)

    with sub_tab3:
        render_trade_list(positions)


def render_statistics_overview(positions):
    """서브탭 1: 전체 통계 Overview (3대 핵심 차트)"""
    st.markdown("### 📊 Trading Performance Analysis")

    # 통계 계산
    stats = TradeStats.calculate_statistics(positions)

    # 1. Performance Summary (4개 메트릭)
    st.markdown("#### Performance Summary")
    col1, col2, col3, col4 = st.columns(4)

    win_loss_metrics = stats.get('win_loss_metrics', {})

    with col1:
        st.metric(
            "Total Trades",
            f"{stats['closed_trades']}",
            help="청산된 포지션 수"
        )

    with col2:
        st.metric(
            "Win Rate",
            f"{win_loss_metrics.get('win_rate', 0):.1f}%",
            help="승률 (이익 거래 / 전체 거래)"
        )

    with col3:
        st.metric(
            "Avg R/R Ratio",
            f"{win_loss_metrics.get('reward_risk_ratio', 0):.2f}",
            help="평균 손익비 (평균 이익 / 평균 손실)"
        )

    with col4:
        st.metric(
            "Profit Factor",
            f"{win_loss_metrics.get('profit_factor', 0):.2f}",
            help="총 이익 / 총 손실 (1.0 이상이면 수익)"
        )

    st.markdown("---")

    # 2. Equity Curve (누적 손익 곡선)
    st.markdown("#### 📈 Equity Curve (누적 손익)")
    render_equity_curve(stats.get('equity_curve', {}))

    st.markdown("---")

    # 3. Win/Loss Distribution (손익 분포 히스토그램)
    st.markdown("#### 📊 Win/Loss Distribution (거래별 손익 분포)")
    render_win_loss_histogram(stats.get('win_loss_histogram', {}))

    st.markdown("---")

    # 4. Stock Contribution (종목별 손익 기여도)
    st.markdown("#### 💰 Stock Contribution (종목별 손익 기여도)")
    render_stock_contribution(stats.get('stock_contribution', {}))


def render_position_details(positions):
    """서브탭 2: 개별 포지션 상세 분석"""
    st.markdown("### Position Details")

    pos_df = pd.DataFrame(positions)

    # 포지션 선택 드롭다운
    position_id = st.selectbox(
        "Select a Position to Review",
        pos_df['position_id'].tolist(),
        format_func=lambda x: f"{pos_df[pos_df['position_id']==x]['entry_date'].values[0]} - {pos_df[pos_df['position_id']==x]['stock_name'].values[0]} ({pos_df[pos_df['position_id']==x]['status'].values[0]}) P/L: {pos_df[pos_df['position_id']==x]['pnl'].values[0]:,.0f}"
    )

    if position_id:
        position = pos_df[pos_df['position_id'] == position_id].iloc[0]

        col1, col2 = st.columns([1, 2])

        with col1:
            st.markdown("#### Position Info")
            st.write(f"**Stock:** {position['stock_name']} ({position['stock_code']})")
            st.write(f"**Status:** {position['status']}")
            st.write(f"**Entry Date:** {position['entry_date']}")
            st.write(f"**Exit Date:** {position['exit_date']}")
            st.write(f"**Avg Buy Price:** {position['avg_buy_price']:,.0f}")
            st.write(f"**Avg Sell Price:** {position['avg_sell_price']:,.0f}")
            st.write(f"**Total Qty:** {position['qty']:,}")

            st.markdown("---")

            # 초기 투자 원금 표시
            st.metric("Initial Investment", f"{position['initial_investment']:,.0f} KRW")

            # 손익 및 수익률 표시
            st.metric(
                "Realized P&L",
                f"{position['pnl']:,.0f} KRW",
                delta=f"{position['pnl_pct']:.2f}%"
            )

            st.markdown("---")

            st.markdown("#### Executions")
            exec_df = pd.DataFrame(position['trades'])
            st.dataframe(
                exec_df[['ctr_dt', 'ctr_tm', 'sll_by_dv_cd_nm', 'ctr_unpr', 'ctr_qty', 'ctr_no']],
                hide_index=True
            )

            # Journal Entry Form
            st.markdown("---")
            st.markdown("#### Journal Entry")

            with st.form("journal_form"):
                strategy = st.text_input("Strategy (Setup)")
                emotion = st.selectbox("Emotion", ["Neutral", "Excited", "Fearful", "Greedy", "Bored"])
                memo = st.text_area("Memo")
                submitted = st.form_submit_button("Save Entry")

                if submitted:
                    st.success("Journal entry saved (Simulation)")
                    # TODO: db.save_journal_entry(...)

        with col2:
            st.markdown("#### Chart Analysis")
            if st.button("Load Chart"):
                with st.spinner("Loading chart..."):
                    # Fetch chart data around the trade date
                    chart_data = KiwoomAPI.get_daily_chart(position['stock_code'], position['entry_date'])

                    if chart_data:
                        try:
                            st.write(f"Loaded {len(chart_data)} candles.")
                            st.json(chart_data[:5])  # Show first 5 for inspection
                        except Exception as e:
                            st.error(f"Error plotting chart: {e}")
                    else:
                        st.warning("Could not load chart data.")


def render_trade_list(positions):
    """서브탭 3: 전체 거래 목록"""
    st.markdown("### Trade List")

    pos_df = pd.DataFrame(positions)

    # 필터 옵션
    col1, col2, col3 = st.columns(3)

    with col1:
        status_filter = st.selectbox("Status", ["All", "OPEN", "CLOSED"])

    with col2:
        # 종목 필터
        all_stocks = ["All"] + sorted(pos_df['stock_name'].unique().tolist())
        stock_filter = st.selectbox("Stock", all_stocks)

    with col3:
        # 정렬 기준
        sort_by = st.selectbox("Sort by", ["Entry Date", "P&L", "P&L %"])

    # 필터 적용
    filtered_df = pos_df.copy()

    if status_filter != "All":
        filtered_df = filtered_df[filtered_df['status'] == status_filter]

    if stock_filter != "All":
        filtered_df = filtered_df[filtered_df['stock_name'] == stock_filter]

    # 정렬
    if sort_by == "Entry Date":
        filtered_df = filtered_df.sort_values('entry_date', ascending=False)
    elif sort_by == "P&L":
        filtered_df = filtered_df.sort_values('pnl', ascending=False)
    elif sort_by == "P&L %":
        filtered_df = filtered_df.sort_values('pnl_pct', ascending=False)

    # 테이블 표시
    display_df = filtered_df[[
        'position_id', 'status', 'stock_name', 'entry_date', 'exit_date',
        'initial_investment', 'pnl', 'pnl_pct'
    ]].copy()

    display_df.columns = [
        'Position ID', 'Status', 'Stock', 'Entry', 'Exit',
        'Investment', 'P&L (KRW)', 'P&L (%)'
    ]

    # 수익률에 따라 색상 표시 (스타일링)
    def color_pnl(val):
        if isinstance(val, (int, float)):
            color = 'green' if val > 0 else 'red' if val < 0 else 'gray'
            return f'color: {color}'
        return ''

    styled_df = display_df.style.map(color_pnl, subset=['P&L (KRW)', 'P&L (%)'])

    st.dataframe(styled_df, hide_index=True)

    # 요약 통계
    st.markdown("---")
    st.markdown("### Summary (Filtered)")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Positions", len(filtered_df))

    with col2:
        closed_df = filtered_df[filtered_df['status'] == 'CLOSED']
        win_count = len(closed_df[closed_df['pnl'] > 0])
        total_closed = len(closed_df)
        win_rate = (win_count / total_closed * 100) if total_closed > 0 else 0
        st.metric("Win Rate", f"{win_rate:.1f}%")

    with col3:
        total_pnl = closed_df['pnl'].sum() if not closed_df.empty else 0
        st.metric("Total P&L", f"{total_pnl:,.0f} KRW")
