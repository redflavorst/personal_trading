import pandas as pd

class TradeGrouper:
    @staticmethod
    def group_by_position(trades_df):
        """
        Groups raw trades into positions.
        A position is defined as a sequence of trades starting from 0 holding to 0 holding.
        """
        if trades_df.empty:
            return []

        # Ensure sorted by date/time (kt00007 fields)
        # ctr_dt: 체결일, ctr_tm: 체결시간, io_tp: 매수/매도 (매수=2를 먼저), ctr_no: 체결번호
        # 같은 시간에 매수/매도가 섞여있으면 매수를 먼저 처리해야 포지션이 올바르게 계산됨
        trades_df = trades_df.copy()
        trades_df['_sort_io'] = trades_df['io_tp'].apply(lambda x: 0 if str(x) == '2' else 1)
        trades_df = trades_df.sort_values(by=['ctr_dt', 'ctr_tm', '_sort_io', 'ctr_no'])
        trades_df = trades_df.drop(columns=['_sort_io'])

        positions = []

        # Group by stock first
        grouped = trades_df.groupby('stk_cd')
        
        for stock_code, group in grouped:
            current_position = []
            current_qty = 0
            
            for _, trade in group.iterrows():
                # Determine direction using io_tp code (more reliable than Korean text)
                # io_tp: "2" = 매수(Buy), "1" = 매도(Sell)
                qty = trade['ctr_qty']
                io_tp = str(trade.get('io_tp', ''))

                if io_tp == "2":  # 매수
                    direction = 1
                elif io_tp == "1":  # 매도
                    direction = -1
                else:
                    # Fallback to text matching if io_tp not available
                    trade_type = str(trade.get('sll_by_dv_cd_nm', '')).lower()
                    if 'buy' in trade_type or '매수' in trade_type:
                        direction = 1
                    elif 'sell' in trade_type or '매도' in trade_type:
                        direction = -1
                    else:
                        continue  # Skip unknown types
                
                # Add to current position group
                current_position.append(trade)
                current_qty += (qty * direction)
                
                # Check if position is closed (qty goes to 0)
                # Note: This assumes we start from 0. If history is partial, this might be off.
                # For MVP, we assume simple long-only or clean history.
                if current_qty == 0:
                    # Position closed
                    positions.append(TradeGrouper._create_position_summary(current_position))
                    current_position = []
            
            # If there are remaining trades (open position), add them too
            if current_position:
                # Check if this is a negative position (sold more than bought)
                # This happens when user sells pre-existing holdings
                is_negative = current_qty < 0
                positions.append(TradeGrouper._create_position_summary(
                    current_position,
                    is_open=(not is_negative)  # Treat negative positions as closed
                ))
                
        # Sort positions by entry date descending
        return sorted(positions, key=lambda x: x['entry_date'], reverse=True)

    @staticmethod
    def _create_position_summary(trades, is_open=False):
        first_trade = trades[0]
        last_trade = trades[-1]
        
        # Calculate aggregates
        total_buy_qty = 0
        total_buy_amt = 0
        total_sell_qty = 0
        total_sell_amt = 0
        buy_fee = 0
        sell_fee = 0
        total_tax = 0

        for t in trades:
            qty = t['ctr_qty']
            price = t['ctr_unpr']
            io_tp = str(t.get('io_tp', ''))

            if io_tp == "2":  # 매수
                total_buy_qty += qty
                total_buy_amt += (qty * price)
                buy_fee += t['cmsn']
            elif io_tp == "1":  # 매도
                total_sell_qty += qty
                total_sell_amt += (qty * price)
                sell_fee += t['cmsn']
                total_tax += t['tax']

        avg_buy_price = total_buy_amt / total_buy_qty if total_buy_qty > 0 else 0
        avg_sell_price = total_sell_amt / total_sell_qty if total_sell_qty > 0 else 0

        # 초기 투자 원금 = 매수 금액 + 매수 수수료 (실제 투입 비용)
        initial_investment = total_buy_amt + buy_fee

        # 매수 없이 매도만 있는 경우 (기존 보유분 매도) - 손익 계산 불가
        # 이 경우 손익을 0으로 처리하고 별도 표시
        if total_buy_qty == 0 and total_sell_qty > 0:
            # 기존 보유분 매도 - 매수 기록이 없어 정확한 손익 계산 불가
            realized_pl = 0
            realized_pl_pct = 0
            is_open = False  # 강제로 CLOSED 처리하되 손익은 0
        else:
            # Realized P/L (only for closed portion)
            # P&L ($) = 매도 금액 - 매수 금액 - 전체 수수료 - 세금
            realized_pl = total_sell_amt - total_buy_amt - buy_fee - sell_fee - total_tax

            # P&L (%) = (P&L $ / 초기 투자 원금) × 100
            realized_pl_pct = (realized_pl / initial_investment * 100) if initial_investment > 0 else 0
        
        return {
            'position_id': f"{first_trade['ctr_dt']}_{first_trade['stk_cd']}", # Simple ID
            'stock_code': first_trade['stk_cd'],
            'stock_name': first_trade['stk_nm'],
            'entry_date': first_trade['ctr_dt'],
            'entry_time': first_trade.get('ctr_tm', ''),
            'exit_date': last_trade['ctr_dt'] if not is_open else "-",
            'exit_time': last_trade.get('ctr_tm', '') if not is_open else "-",
            'status': "OPEN" if is_open else "CLOSED",
            'avg_buy_price': avg_buy_price,
            'avg_sell_price': avg_sell_price,
            'qty': total_buy_qty, # Max exposure? or current holding? Let's show total bought.
            'initial_investment': initial_investment,
            'pnl': realized_pl,
            'pnl_pct': realized_pl_pct,
            'trades': trades # Raw executions
        }
