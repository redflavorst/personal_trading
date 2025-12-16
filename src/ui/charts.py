import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

def render_winrate_chart(win_rate, avg_rr):
    """승률 vs 손익비 차트"""
    fig = go.Figure()

    # 승률 바
    fig.add_trace(go.Bar(
        name='Win Rate (%)',
        x=['Win Rate'],
        y=[win_rate],
        text=[f'{win_rate:.1f}%'],
        textposition='auto',
        marker_color='#2ecc71' if win_rate >= 60 else '#f39c12' if win_rate >= 50 else '#e74c3c'
    ))

    # 손익비 바
    fig.add_trace(go.Bar(
        name='Risk/Reward Ratio',
        x=['R:R Ratio'],
        y=[avg_rr],
        text=[f'{avg_rr:.2f}'],
        textposition='auto',
        marker_color='#2ecc71' if avg_rr >= 1.5 else '#f39c12' if avg_rr >= 1.0 else '#e74c3c'
    ))

    fig.update_layout(
        title="Win Rate vs Risk/Reward",
        yaxis_title="Value",
        showlegend=False,
        height=300
    )

    st.plotly_chart(fig, width='stretch')

    # 평가 메시지
    if win_rate >= 60 and avg_rr >= 1.5:
        st.success("✅ 양호한 트레이딩 (높은 승률 + 좋은 손익비)")
    elif win_rate >= 50 or avg_rr >= 1.5:
        st.warning("⚠️ 보통 수준 (승률 또는 손익비 개선 필요)")
    else:
        st.error("❌ 개선 필요 (승률과 손익비 모두 낮음)")


def render_pnl_distribution(positions):
    """거래 규모 대비 수익률 분산 차트"""
    if not positions:
        st.info("No data available")
        return

    df = pd.DataFrame(positions)

    # 색상: 수익(초록), 손실(빨강)
    df['color'] = df['pnl_pct'].apply(lambda x: '🟢 Profit' if x > 0 else '🔴 Loss')

    fig = px.scatter(
        df,
        x='initial_investment',
        y='pnl_pct',
        color='color',
        hover_data=['stock_name', 'pnl'],
        title="P&L Distribution (Investment vs Return %)",
        labels={
            'initial_investment': 'Initial Investment (KRW)',
            'pnl_pct': 'Return (%)',
            'color': 'Result'
        },
        color_discrete_map={'🟢 Profit': '#2ecc71', '🔴 Loss': '#e74c3c'}
    )

    fig.update_layout(height=300)
    st.plotly_chart(fig, width='stretch')


def render_hourly_performance(hourly_data):
    """시간대별 성과 막대 차트"""
    if not hourly_data:
        st.info("시간대별 데이터가 없습니다 (거래 시간 정보 필요)")
        return

    df = pd.DataFrame(list(hourly_data.items()), columns=['Time', 'Avg Return (%)'])

    fig = px.bar(
        df,
        x='Time',
        y='Avg Return (%)',
        title="Performance by Time of Day",
        color='Avg Return (%)',
        color_continuous_scale=['red', 'yellow', 'green']
    )

    fig.update_layout(height=300)
    st.plotly_chart(fig, width='stretch')


def render_equity_curve(positions, unrealized_pnl=None):
    """누적 손익 곡선 (Equity Curve) - 기간 선택 기능 포함"""
    from datetime import datetime, timedelta
    from src.logic.trade_stats import TradeStats

    if not positions:
        st.info("데이터가 충분하지 않습니다.")
        return

    # 기간 선택 버튼
    period_options = ["1W", "1M", "3M", "6M", "YTD", "1Y", "All"]
    selected_period = st.radio(
        "기간 선택",
        period_options,
        horizontal=True,
        index=4,  # 기본값: YTD
        key="equity_period_filter"
    )

    # 기간에 따른 시작일 계산
    today = datetime.now()
    if selected_period == "1W":
        start_date = (today - timedelta(days=7)).strftime("%Y%m%d")
    elif selected_period == "1M":
        start_date = (today - timedelta(days=30)).strftime("%Y%m%d")
    elif selected_period == "3M":
        start_date = (today - timedelta(days=90)).strftime("%Y%m%d")
    elif selected_period == "6M":
        start_date = (today - timedelta(days=180)).strftime("%Y%m%d")
    elif selected_period == "YTD":
        start_date = datetime(today.year, 1, 1).strftime("%Y%m%d")
    elif selected_period == "1Y":
        start_date = (today - timedelta(days=365)).strftime("%Y%m%d")
    else:  # All
        start_date = None

    # 포지션 필터링 (exit_date 기준)
    if start_date:
        filtered_positions = [
            p for p in positions
            if p['status'] == 'OPEN' or (p['exit_date'] != '-' and p['exit_date'] >= start_date)
        ]
        closed_count = len([p for p in filtered_positions if p['status'] == 'CLOSED'])
        total_count = len([p for p in positions if p['status'] == 'CLOSED'])
        period_label = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:]}"
        st.caption(f"📌 {period_label} 이후 청산 기준 ({closed_count}/{total_count}건)")
    else:
        filtered_positions = positions
        total_count = len([p for p in positions if p['status'] == 'CLOSED'])
        st.caption(f"📌 전체 기간 ({total_count}건)")

    # 필터링된 데이터로 통계 재계산
    stats = TradeStats.calculate_statistics(filtered_positions, unrealized_pnl=unrealized_pnl)
    equity_curve_data = stats.get('equity_curve', {})

    if not equity_curve_data or not equity_curve_data.get('dates'):
        st.info("선택한 기간에 데이터가 없습니다.")
        return

    dates = equity_curve_data['dates']
    cumulative_pnl = equity_curve_data['cumulative_pnl']
    has_unrealized = equity_curve_data.get('has_unrealized', False)

    fig = go.Figure()

    # 메인 라인 (그라데이션 효과)
    fig.add_trace(go.Scatter(
        x=dates,
        y=cumulative_pnl,
        mode='lines',
        name='Cumulative P&L',
        line=dict(color='#3498db', width=3, shape='spline'),
        fill='tozeroy',
        fillcolor='rgba(52, 152, 219, 0.1)',
        hovertemplate='<b>Date</b>: %{x}<br><b>P&L</b>: ₩%{y:,.0f}<extra></extra>'
    ))

    # 0선 추가
    fig.add_hline(y=0, line_dash="dash", line_color="gray", line_width=1.5, opacity=0.6)

    # 레이아웃 설정 (트레이딩 차트 스타일)
    fig.update_layout(
        title={
            'text': f"Equity Curve ({selected_period})",
            'font': {'size': 20, 'color': '#2c3e50', 'family': 'Arial Black'}
        },
        xaxis_title="Date",
        yaxis_title="Cumulative P&L (KRW)",
        height=450,
        hovermode='x unified',
        plot_bgcolor='#fafafa',
        paper_bgcolor='white',
        font=dict(family="Arial, sans-serif", size=12, color="#2c3e50"),
        margin=dict(l=60, r=40, t=60, b=50),
        xaxis=dict(
            showgrid=True,
            gridwidth=1,
            gridcolor='#ecf0f1',
            zeroline=False,
            showline=True,
            linewidth=2,
            linecolor='#bdc3c7'
        ),
        yaxis=dict(
            showgrid=True,
            gridwidth=1,
            gridcolor='#ecf0f1',
            zeroline=True,
            zerolinewidth=2,
            zerolinecolor='#95a5a6',
            tickformat=',.0f',
            tickprefix='₩',
            showline=True,
            linewidth=2,
            linecolor='#bdc3c7'
        )
    )

    st.plotly_chart(fig, use_container_width=True)

    # 미실현 손익 포함 여부 표시
    if has_unrealized:
        st.caption("📌 오늘 날짜에 미실현 평가손익이 포함되어 있습니다.")

    # 요약 통계 표시
    if cumulative_pnl:
        final_pnl = cumulative_pnl[-1]
        max_pnl = max(cumulative_pnl)
        min_pnl = min(cumulative_pnl)

        col1, col2, col3 = st.columns(3)
        with col1:
            label = "최종 누적손익 (실현+미실현)" if has_unrealized else "최종 누적손익"
            st.metric(label, f"₩{final_pnl:,.0f}")
        with col2:
            st.metric("최고점", f"₩{max_pnl:,.0f}")
        with col3:
            st.metric("최저점", f"₩{min_pnl:,.0f}")


def render_win_loss_histogram(histogram_data):
    """거래별 손익 분포 히스토그램"""
    if not histogram_data or not histogram_data.get('pnl_pct'):
        st.info("데이터가 충분하지 않습니다.")
        return

    pnl_pct = histogram_data['pnl_pct']

    # 색상 구분을 위해 데이터 분리
    wins = [x for x in pnl_pct if x > 0]
    losses = [x for x in pnl_pct if x < 0]

    fig = go.Figure()

    # 손실 히스토그램 (빨강)
    if losses:
        fig.add_trace(go.Histogram(
            x=losses,
            name='Losses',
            marker_color='#e74c3c',
            opacity=0.7,
            xbins=dict(size=1)
        ))

    # 수익 히스토그램 (초록)
    if wins:
        fig.add_trace(go.Histogram(
            x=wins,
            name='Wins',
            marker_color='#2ecc71',
            opacity=0.7,
            xbins=dict(size=1)
        ))

    fig.update_layout(
        title="Win/Loss Distribution (거래별 손익률 분포)",
        xaxis_title="Return (%)",
        yaxis_title="Number of Trades",
        height=400,
        barmode='overlay',
        showlegend=True,
        xaxis=dict(
            dtick=5  # x축을 5% 단위로 표시
        )
    )

    # 0선 추가
    fig.add_vline(x=0, line_dash="dash", line_color="gray", opacity=0.5)

    st.plotly_chart(fig, width='stretch')


def render_stock_contribution(stock_data):
    """종목별 기여도 파이 차트"""
    if not stock_data:
        st.info("No data available")
        return

    df = pd.DataFrame(list(stock_data.items()), columns=['Stock', 'P&L'])

    # 음수 값 처리 (파이 차트는 양수만 표시 가능)
    # 수익/손실 종목 분리
    profit_stocks = df[df['P&L'] > 0]
    loss_stocks = df[df['P&L'] < 0]

    if not profit_stocks.empty:
        st.markdown("#### 수익 기여 종목")
        fig_profit = px.pie(
            profit_stocks,
            values='P&L',
            names='Stock',
            title="Profit Contribution by Stock",
            color_discrete_sequence=px.colors.sequential.Greens
        )
        fig_profit.update_layout(height=300)
        st.plotly_chart(fig_profit, width='stretch')

    if not loss_stocks.empty:
        st.markdown("#### 손실 기여 종목")
        loss_stocks_abs = loss_stocks.copy()
        loss_stocks_abs['P&L'] = loss_stocks_abs['P&L'].abs()

        fig_loss = px.pie(
            loss_stocks_abs,
            values='P&L',
            names='Stock',
            title="Loss Contribution by Stock",
            color_discrete_sequence=px.colors.sequential.Reds
        )
        fig_loss.update_layout(height=300)
        st.plotly_chart(fig_loss, width='stretch')
