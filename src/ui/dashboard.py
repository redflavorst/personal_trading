import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta

def render_dashboard(db):
    st.subheader("Dashboard")
    
    # Date Filter
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", datetime.now() - timedelta(days=30))
    with col2:
        end_date = st.date_input("End Date", datetime.now())
        
    # Fetch Data from new trade_executions table
    trades = db.get_trade_executions(start_date.strftime("%Y%m%d"), end_date.strftime("%Y%m%d"))

    if not trades:
        st.warning("No trades found for the selected period.")
        return

    df = pd.DataFrame(trades)

    # Calculate Metrics
    total_trades = len(df)

    # kt00015 필드 사용: io_tp_nm (입출구분명)
    buy_trades = df[df['io_tp_nm'].str.contains('매수', na=False)]
    sell_trades = df[df['io_tp_nm'].str.contains('매도', na=False)]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total Trades", total_trades)
    col2.metric("Buy Count", len(buy_trades))
    col3.metric("Sell Count", len(sell_trades))

    # Charts
    st.markdown("### Trade Activity")

    # Daily Trade Count (kt00015: trde_dt)
    daily_counts = df.groupby('trde_dt').size().reset_index(name='count')
    fig = px.bar(daily_counts, x='trde_dt', y='count', title="Daily Trade Volume")
    st.plotly_chart(fig, width='stretch')

    # Recent Trades
    st.markdown("### Recent Trades")
    # kt00015 필드: trde_dt, stk_nm, io_tp_nm, trde_unit, trde_qty_jwa_cnt, trde_no
    display_cols = ['trde_dt', 'stk_nm', 'io_tp_nm', 'trde_unit', 'trde_qty_jwa_cnt', 'trde_no']
    df_display = df[display_cols].copy()
    df_display.columns = ['거래일', '종목명', '매매구분', '거래단가', '거래수량', '거래번호']
    st.dataframe(df_display, width='stretch', hide_index=True)
