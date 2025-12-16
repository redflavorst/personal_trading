"""
PositionManager - 포지션 매칭 및 손익 계산

평균단가 기준 손익 계산, FIFO 기준 보유일수 계산
융자/현금 포지션 분리 관리
"""

from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from .position import Position, ClosedTrade, ClosedPosition, BuyLot


class PositionManager:
    """포지션 관리 및 손익 계산"""

    def __init__(self, db):
        self.db = db
        self.open_positions: Dict[str, Dict] = {
            'CASH': {},   # {stock_code: Position}
            'LOAN': {}    # {(stock_code, loan_dt): Position}
        }
        self.closed_trades: List[ClosedTrade] = []
        self.closed_positions: List[ClosedPosition] = []
        self.interest_by_loan: Dict[Tuple[str, str], float] = {}

        # 포지션별 ClosedTrade 추적 (완전 청산 시 집계용)
        self._position_trades: Dict[str, List[ClosedTrade]] = defaultdict(list)

    def calculate_pnl(self, year: Optional[int] = None) -> dict:
        """
        손익 계산 (전체 또는 특정 연도)

        Args:
            year: 연도 필터 (None이면 전체 기간)

        Returns:
            dict: {
                'closed_trades': [ClosedTrade, ...],
                'closed_positions': [ClosedPosition, ...],
                'open_positions': [Position, ...],
                'summary': {...}
            }
        """
        # 초기화
        self.open_positions = {'CASH': {}, 'LOAN': {}}
        self.closed_trades = []
        self.closed_positions = []
        self._position_trades = defaultdict(list)

        # 1. 이자비용 선처리 (loan_dt별 합산)
        self._preload_interest_costs(year)

        # 2. 전체 매매 내역 조회 (체결일+시간 순 정렬)
        trades = self._get_sorted_trades(year)

        # 3. 시간순 순회하며 포지션 관리
        for trade in trades:
            if trade['in_out_tp'] in ('매수', '입고'):
                self._process_buy(trade)
            elif trade['in_out_tp'] == '매도':
                self._process_sell(trade)

        # 4. 결과 반환
        return self._build_result(year)

    def _preload_interest_costs(self, year: Optional[int] = None):
        """이자비용 선처리 (loan_dt별 합산)"""
        self.interest_by_loan = {}

        if year:
            start_date = f"{year}0101"
            end_date = f"{year}1231"
            expenses = self.db.get_expense_log(start_date, end_date)
        else:
            expenses = self.db.get_expense_log()

        for exp in expenses:
            if exp['interest_fee'] > 0 and exp['loan_dt']:
                stock_code = exp['stock_code'] or ''
                loan_dt = exp['loan_dt']
                key = (stock_code, loan_dt)
                self.interest_by_loan[key] = self.interest_by_loan.get(key, 0) + exp['interest_fee']

    def _get_sorted_trades(self, year: Optional[int] = None) -> List[dict]:
        """전체 매매 내역 조회 (체결일+시간 순 정렬)"""
        if year:
            # 해당 연도 + 이전 연도 전체 (이월 포지션 계산 위해)
            # 단, 데이터 시작일부터 해당 연도 말까지
            end_date = f"{year}1231"
            trades = self.db.get_trading_activity(end_date=end_date)
        else:
            trades = self.db.get_trading_activity()

        # 체결일 + 매수/입고 우선 + 거래번호 순 정렬
        # 동일 체결일 내에서 매수/입고를 먼저 처리해야 포지션이 있는 상태에서 매도 가능
        trades.sort(key=lambda x: (
            x.get('contract_dt', x.get('trde_dt', '')),
            0 if x.get('in_out_tp') in ('매수', '입고') else 1,  # 매수/입고 우선
            x.get('trade_no', '')
        ))

        return trades

    def _process_buy(self, trade: dict):
        """매수 거래 처리 - 동일 포지션에 평균단가로 통합"""
        stock_code = trade['stock_code']
        stock_name = trade['stock_name'] or stock_code
        qty = trade['trade_qty']
        price = trade['trade_unit_price']
        fee = trade['cmsn_tax_sum']
        date = trade['contract_dt'] or trade['trde_dt']
        tx_id = trade['t_pk']
        loan_dt = trade['loan_dt']

        # 포지션 유형 결정
        if loan_dt:  # 융자 매수
            key = (stock_code, loan_dt)
            positions = self.open_positions['LOAN']
            if key not in positions:
                positions[key] = Position(
                    stock_code=stock_code,
                    stock_name=stock_name,
                    position_type='LOAN',
                    loan_dt=loan_dt
                )
            positions[key].add_buy(tx_id, date, qty, price, fee)
        else:  # 현금 매수
            positions = self.open_positions['CASH']
            if stock_code not in positions:
                positions[stock_code] = Position(
                    stock_code=stock_code,
                    stock_name=stock_name,
                    position_type='CASH',
                    loan_dt=None
                )
            positions[stock_code].add_buy(tx_id, date, qty, price, fee)

    def _process_sell(self, trade: dict):
        """매도 거래 처리 - 평균단가로 손익 계산, FIFO로 보유일수 계산"""
        stock_code = trade['stock_code']
        sell_qty = trade['trade_qty']
        sell_price = trade['trade_unit_price']
        sell_fee = trade['cmsn_tax_sum']
        sell_date = trade['contract_dt'] or trade['trde_dt']
        loan_repay_amt = trade.get('loan_repay_amt', 0) or 0

        # 1순위: 융자상환 매도 (loan_repay_amt > 0)
        if loan_repay_amt > 0:
            loan_dt = trade['loan_dt']
            key = (stock_code, loan_dt)

            if key in self.open_positions['LOAN']:
                position = self.open_positions['LOAN'][key]
                position_key = f"LOAN:{stock_code}:{loan_dt}"

                # 매도 수량이 보유 수량 초과 시 조정
                actual_sell_qty = min(sell_qty, position.total_qty)
                if actual_sell_qty <= 0:
                    return

                # 이자비용 비례 배분 (매도 전 수량 기준)
                total_interest = self.interest_by_loan.get(key, 0)
                interest_ratio = actual_sell_qty / position.total_qty if position.total_qty > 0 else 0

                # 평균단가 기준 손익 계산 + FIFO 보유일수
                closed_trade = position.sell(sell_date, actual_sell_qty, sell_price, sell_fee)

                # 이자비용 설정
                closed_trade.interest_cost = total_interest * interest_ratio
                closed_trade.net_pnl = closed_trade.gross_pnl - closed_trade.interest_cost
                closed_trade.pnl_ratio = (closed_trade.net_pnl / closed_trade.cost_basis * 100) if closed_trade.cost_basis > 0 else 0

                # 사용된 이자비용 차감
                self.interest_by_loan[key] = total_interest * (1 - interest_ratio)

                self.closed_trades.append(closed_trade)
                self._position_trades[position_key].append(closed_trade)

                # 완전 청산 시 ClosedPosition 생성
                if position.is_fully_closed():
                    self._finalize_position(position, position_key)
                    del self.open_positions['LOAN'][key]

        # 2순위: 일반 매도 → 현금 포지션
        else:
            if stock_code in self.open_positions['CASH']:
                position = self.open_positions['CASH'][stock_code]
                position_key = f"CASH:{stock_code}"

                # 매도 수량이 보유 수량 초과 시 조정
                actual_sell_qty = min(sell_qty, position.total_qty)
                if actual_sell_qty <= 0:
                    return

                # 평균단가 기준 손익 계산 + FIFO 보유일수
                closed_trade = position.sell(sell_date, actual_sell_qty, sell_price, sell_fee)
                closed_trade.interest_cost = 0
                closed_trade.net_pnl = closed_trade.gross_pnl

                self.closed_trades.append(closed_trade)
                self._position_trades[position_key].append(closed_trade)

                # 완전 청산 시 ClosedPosition 생성
                if position.is_fully_closed():
                    self._finalize_position(position, position_key)
                    del self.open_positions['CASH'][stock_code]

    def _finalize_position(self, position: Position, position_key: str):
        """완전 청산된 포지션 집계"""
        trades = self._position_trades.get(position_key, [])
        if not trades:
            return

        # 집계
        total_sell_qty = sum(t.sell_qty for t in trades)
        total_sell_amount = sum(t.sell_amount for t in trades)
        total_gross_pnl = sum(t.gross_pnl for t in trades)
        total_interest = sum(t.interest_cost for t in trades)
        total_net_pnl = sum(t.net_pnl for t in trades)
        total_cost_basis = sum(t.cost_basis for t in trades)

        # 평균 매도단가
        avg_sell_price = total_sell_amount / total_sell_qty if total_sell_qty > 0 else 0

        # 기간
        first_buy_date = min(t.first_buy_date for t in trades if t.first_buy_date)
        last_sell_date = max(t.sell_date for t in trades)

        # 평균 보유일수 (수량 가중)
        total_weighted_days = sum(t.holding_days * t.sell_qty for t in trades)
        total_holding_days = int(total_weighted_days / total_sell_qty) if total_sell_qty > 0 else 0

        closed_pos = ClosedPosition(
            stock_code=position.stock_code,
            stock_name=position.stock_name,
            position_type=position.position_type,
            loan_dt=position.loan_dt,
            total_buy_qty=total_sell_qty,  # 완전 청산이므로 매수=매도
            total_sell_qty=total_sell_qty,
            avg_buy_price=trades[0].avg_buy_price if trades else 0,  # 포지션의 평균단가
            avg_sell_price=avg_sell_price,
            first_buy_date=first_buy_date,
            last_sell_date=last_sell_date,
            total_holding_days=total_holding_days,
            total_gross_pnl=total_gross_pnl,
            total_interest=total_interest,
            total_net_pnl=total_net_pnl,
            pnl_ratio=(total_net_pnl / total_cost_basis * 100) if total_cost_basis > 0 else 0,
            trades=trades
        )

        self.closed_positions.append(closed_pos)

    def _build_result(self, year: Optional[int] = None) -> dict:
        """결과 빌드"""
        # 연도 필터 적용
        if year:
            start_date = f"{year}0101"
            end_date = f"{year}1231"

            filtered_trades = [
                t for t in self.closed_trades
                if start_date <= t.sell_date <= end_date
            ]
            filtered_positions = [
                p for p in self.closed_positions
                if start_date <= p.last_sell_date <= end_date
            ]
        else:
            filtered_trades = self.closed_trades
            filtered_positions = self.closed_positions

        # Open positions to list
        open_positions_list = []
        for pos in self.open_positions['CASH'].values():
            open_positions_list.append(pos)
        for pos in self.open_positions['LOAN'].values():
            open_positions_list.append(pos)

        # 요약 통계
        summary = self._calc_summary(filtered_trades, filtered_positions)

        return {
            'closed_trades': filtered_trades,
            'closed_positions': filtered_positions,
            'open_positions': open_positions_list,
            'summary': summary
        }

    def _calc_summary(self, trades: List[ClosedTrade], positions: List[ClosedPosition]) -> dict:
        """요약 통계 계산"""
        if not trades:
            return {
                'total_trades': 0,
                'total_positions': 0,
                'win_trades': 0,
                'loss_trades': 0,
                'win_rate': 0,
                'total_gross_pnl': 0,
                'total_interest': 0,
                'total_net_pnl': 0,
                'avg_pnl_ratio': 0,
                'avg_holding_days': 0,
                'cash_net_pnl': 0,
                'loan_net_pnl': 0,
            }

        # 거래 기준 통계
        win_trades = [t for t in trades if t.net_pnl > 0]
        loss_trades = [t for t in trades if t.net_pnl <= 0]

        total_gross_pnl = sum(t.gross_pnl for t in trades)
        total_interest = sum(t.interest_cost for t in trades)
        total_net_pnl = sum(t.net_pnl for t in trades)

        # 평균 손익률 (수량 가중)
        total_cost_basis = sum(t.cost_basis for t in trades)
        avg_pnl_ratio = (total_net_pnl / total_cost_basis * 100) if total_cost_basis > 0 else 0

        # 평균 보유일수
        total_qty = sum(t.sell_qty for t in trades)
        total_weighted_days = sum(t.holding_days * t.sell_qty for t in trades)
        avg_holding_days = total_weighted_days / total_qty if total_qty > 0 else 0

        # 포지션 유형별 손익
        cash_trades = [t for t in trades if t.position_type == 'CASH']
        loan_trades = [t for t in trades if t.position_type == 'LOAN']

        cash_net_pnl = sum(t.net_pnl for t in cash_trades)
        loan_net_pnl = sum(t.net_pnl for t in loan_trades)

        return {
            'total_trades': len(trades),
            'total_positions': len(positions),
            'win_trades': len(win_trades),
            'loss_trades': len(loss_trades),
            'win_rate': (len(win_trades) / len(trades) * 100) if trades else 0,
            'total_gross_pnl': total_gross_pnl,
            'total_interest': total_interest,
            'total_net_pnl': total_net_pnl,
            'avg_pnl_ratio': avg_pnl_ratio,
            'avg_holding_days': avg_holding_days,
            'cash_net_pnl': cash_net_pnl,
            'loan_net_pnl': loan_net_pnl,
            'cash_trade_count': len(cash_trades),
            'loan_trade_count': len(loan_trades),
        }

    def get_daily_pnl(self, year: int) -> dict:
        """일별 손익 계산"""
        result = self.calculate_pnl(year)
        trades = result['closed_trades']

        daily_pnl = defaultdict(lambda: {'gross': 0, 'interest': 0, 'net': 0, 'count': 0})

        for trade in trades:
            date = trade.sell_date
            daily_pnl[date]['gross'] += trade.gross_pnl
            daily_pnl[date]['interest'] += trade.interest_cost
            daily_pnl[date]['net'] += trade.net_pnl
            daily_pnl[date]['count'] += 1

        # 누적 계산
        sorted_dates = sorted(daily_pnl.keys())
        cumulative = []
        running_gross = 0
        running_net = 0

        for date in sorted_dates:
            running_gross += daily_pnl[date]['gross']
            running_net += daily_pnl[date]['net']
            cumulative.append({
                'date': date,
                'gross': daily_pnl[date]['gross'],
                'net': daily_pnl[date]['net'],
                'cumulative_gross': running_gross,
                'cumulative_net': running_net
            })

        return {
            'daily': dict(daily_pnl),
            'cumulative': cumulative
        }

    def get_stock_contribution(self, year: int) -> List[dict]:
        """종목별 손익 기여도"""
        result = self.calculate_pnl(year)
        trades = result['closed_trades']

        contribution = defaultdict(lambda: {
            'stock_name': '',
            'trade_count': 0,
            'total_qty': 0,
            'gross_pnl': 0,
            'interest': 0,
            'net_pnl': 0
        })

        for trade in trades:
            code = trade.stock_code
            contribution[code]['stock_name'] = trade.stock_name
            contribution[code]['trade_count'] += 1
            contribution[code]['total_qty'] += trade.sell_qty
            contribution[code]['gross_pnl'] += trade.gross_pnl
            contribution[code]['interest'] += trade.interest_cost
            contribution[code]['net_pnl'] += trade.net_pnl

        # 리스트로 변환 및 정렬
        result_list = []
        for code, data in contribution.items():
            result_list.append({
                'stock_code': code,
                **data
            })

        result_list.sort(key=lambda x: x['net_pnl'], reverse=True)
        return result_list
