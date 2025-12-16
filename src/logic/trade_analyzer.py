"""
Trading Analyzer - 포지션 매칭 및 손익 계산

trading_activity + expense_log 테이블을 사용하여:
1. FIFO + 융자우선 원칙으로 매수-매도 매칭
2. 매도일(청산일) 기준으로 손익 실현
3. 일별/누적 손익 계산 (비용 포함)
"""

from collections import defaultdict
from datetime import datetime, date
import pandas as pd


class TradeAnalyzer:
    """매매 분석 클래스"""

    def __init__(self, db):
        self.db = db

    def get_realized_pnl_by_year(self, year):
        """
        특정 연도에 실현된(매도 완료) 손익 계산.
        매도일 기준으로 손익을 귀속시킴.

        Args:
            year: 연도 (예: 2025)

        Returns:
            dict: {
                'positions': list of closed positions with pnl,
                'daily_pnl': dict {date: gross_pnl},
                'daily_expense': dict {date: expense},
                'daily_net_pnl': dict {date: net_pnl},
                'cumulative_gross': list of (date, cumulative_gross),
                'cumulative_net': list of (date, cumulative_net),
                'summary': {total_gross, total_expense, total_net, ...}
            }
        """
        start_date = f"{year}0101"
        end_date = f"{year}1231"

        # 1. 전체 종목 목록 조회
        all_activities = self.db.get_trading_activity()
        stock_codes = list(set(a['stock_code'] for a in all_activities))

        # 2. 종목별 포지션 매칭 (전체 데이터 대상)
        all_closed_positions = []

        for stock_code in stock_codes:
            positions = self._match_positions_for_stock(stock_code)
            # 해당 연도에 매도(청산)된 포지션만 필터링
            for pos in positions:
                if pos['status'] == 'CLOSED' and pos['sell_date']:
                    sell_date = pos['sell_date']
                    if sell_date >= start_date and sell_date <= end_date:
                        all_closed_positions.append(pos)

        # 3. 일별 매매 손익 집계 (매도일 기준)
        daily_pnl = defaultdict(float)
        for pos in all_closed_positions:
            sell_date = pos['sell_date']
            daily_pnl[sell_date] += pos['realized_pnl']

        # 4. 일별 비용 조회
        expenses = self.db.get_expense_log(start_date, end_date)
        daily_expense = defaultdict(float)
        for exp in expenses:
            trde_dt = exp['trde_dt']
            # 이자비용(출금)만 비용으로 처리
            if exp['interest_fee'] > 0:
                daily_expense[trde_dt] += exp['interest_fee']

        # 5. 모든 날짜 합치기 및 정렬
        all_dates = sorted(set(daily_pnl.keys()) | set(daily_expense.keys()))

        # 6. 일별 순손익 및 누적 계산
        daily_net_pnl = {}
        cumulative_gross = []
        cumulative_net = []

        running_gross = 0
        running_net = 0

        for dt in all_dates:
            gross = daily_pnl.get(dt, 0)
            expense = daily_expense.get(dt, 0)
            net = gross - expense

            daily_net_pnl[dt] = net

            running_gross += gross
            running_net += net

            cumulative_gross.append((dt, running_gross))
            cumulative_net.append((dt, running_net))

        # 7. 요약 통계
        total_gross = sum(daily_pnl.values())
        total_expense = sum(daily_expense.values())
        total_net = total_gross - total_expense

        win_positions = [p for p in all_closed_positions if p['realized_pnl'] > 0]
        loss_positions = [p for p in all_closed_positions if p['realized_pnl'] < 0]

        summary = {
            'year': year,
            'total_positions': len(all_closed_positions),
            'win_count': len(win_positions),
            'loss_count': len(loss_positions),
            'win_rate': (len(win_positions) / len(all_closed_positions) * 100) if all_closed_positions else 0,
            'total_gross_pnl': total_gross,
            'total_expense': total_expense,
            'total_net_pnl': total_net,
            'avg_win': sum(p['realized_pnl'] for p in win_positions) / len(win_positions) if win_positions else 0,
            'avg_loss': sum(p['realized_pnl'] for p in loss_positions) / len(loss_positions) if loss_positions else 0,
        }

        return {
            'positions': all_closed_positions,
            'daily_pnl': dict(daily_pnl),
            'daily_expense': dict(daily_expense),
            'daily_net_pnl': daily_net_pnl,
            'cumulative_gross': cumulative_gross,
            'cumulative_net': cumulative_net,
            'summary': summary
        }

    def _match_positions_for_stock(self, stock_code):
        """
        특정 종목의 매수-매도 매칭 (FIFO + 융자우선).

        융자우선 원칙:
        - 융자(신용)로 매수한 주식은 먼저 매도되어야 함
        - loan_dt가 있는 매수건을 우선 매칭

        Returns:
            list of position dict
        """
        # 매수/매도 내역 조회 (체결일 기준 정렬)
        buys = self.db.get_trading_activity_for_matching(stock_code, '매수')
        sells = self.db.get_trading_activity_for_matching(stock_code, '매도')

        if not buys and not sells:
            return []

        # 매수 큐: 융자 우선 정렬 (loan_dt 있는 것 먼저, 그 다음 trde_dt+proc_tm 순)
        buy_queue = []
        for b in buys:
            buy_queue.append({
                't_pk': b['t_pk'],
                'trade_no': b['trade_no'],
                'trde_dt': b['trde_dt'],
                'proc_tm': b.get('proc_tm', ''),
                'contract_dt': b['contract_dt'],
                'stock_code': b['stock_code'],
                'stock_name': b['stock_name'],
                'qty': b['trade_qty'],
                'remaining_qty': b['trade_qty'],
                'price': b['trade_unit_price'],
                'amt': b['trade_amt'],
                'loan_dt': b['loan_dt'] or '',
                'cmsn_tax_sum': b['cmsn_tax_sum'],
                'is_loan': bool(b['loan_dt']),
            })

        # 융자우선 + 체결일+처리시간 순서 정렬 (FIFO)
        buy_queue.sort(key=lambda x: (not x['is_loan'], x['contract_dt'], x['proc_tm'], x['trade_no']))

        positions = []

        for sell in sells:
            sell_qty = sell['trade_qty']
            sell_price = sell['trade_unit_price']
            sell_date = sell['trde_dt']
            sell_contract_dt = sell['contract_dt']
            sell_amt = sell['trade_amt']
            sell_tax = sell['cmsn_tax_sum']

            # 매칭된 매수 정보
            matched_buys = []
            total_buy_cost = 0
            total_buy_qty = 0
            total_buy_fee = 0

            remaining_sell_qty = sell_qty

            for buy in buy_queue:
                if remaining_sell_qty <= 0:
                    break

                if buy['remaining_qty'] <= 0:
                    continue

                # 매칭 수량 계산
                match_qty = min(remaining_sell_qty, buy['remaining_qty'])

                # 비용 계산 (비율 배분)
                buy_cost_ratio = match_qty / buy['qty'] if buy['qty'] > 0 else 0
                matched_buy_cost = buy['price'] * match_qty
                matched_buy_fee = buy['cmsn_tax_sum'] * buy_cost_ratio

                matched_buys.append({
                    't_pk': buy['t_pk'],
                    'contract_dt': buy['contract_dt'],
                    'qty': match_qty,
                    'price': buy['price'],
                    'cost': matched_buy_cost,
                    'fee': matched_buy_fee,
                    'loan_dt': buy['loan_dt'],
                })

                total_buy_cost += matched_buy_cost
                total_buy_qty += match_qty
                total_buy_fee += matched_buy_fee

                buy['remaining_qty'] -= match_qty
                remaining_sell_qty -= match_qty

            if total_buy_qty > 0:
                # 손익 계산
                # 매도금액 - 매수원금 - 매수수수료 - 매도세금
                sell_proceeds = sell_price * total_buy_qty
                realized_pnl = sell_proceeds - total_buy_cost - total_buy_fee - sell_tax

                avg_buy_price = total_buy_cost / total_buy_qty if total_buy_qty > 0 else 0
                pnl_pct = (realized_pnl / total_buy_cost * 100) if total_buy_cost > 0 else 0

                # 가장 이른 매수일
                earliest_buy = min(matched_buys, key=lambda x: x['contract_dt'])

                positions.append({
                    'stock_code': sell['stock_code'],
                    'stock_name': sell['stock_name'],
                    'status': 'CLOSED',
                    'buy_date': earliest_buy['contract_dt'],
                    'sell_date': sell_date,
                    'sell_contract_dt': sell_contract_dt,
                    'qty': total_buy_qty,
                    'avg_buy_price': avg_buy_price,
                    'sell_price': sell_price,
                    'buy_cost': total_buy_cost,
                    'sell_proceeds': sell_proceeds,
                    'buy_fee': total_buy_fee,
                    'sell_tax': sell_tax,
                    'realized_pnl': realized_pnl,
                    'pnl_pct': pnl_pct,
                    'matched_buys': matched_buys,
                    'is_loan': any(b['loan_dt'] for b in matched_buys),
                })

        # 남은 매수 (미청산 포지션)
        for buy in buy_queue:
            if buy['remaining_qty'] > 0:
                positions.append({
                    'stock_code': buy['stock_code'],
                    'stock_name': buy['stock_name'],
                    'status': 'OPEN',
                    'buy_date': buy['contract_dt'],
                    'sell_date': None,
                    'qty': buy['remaining_qty'],
                    'avg_buy_price': buy['price'],
                    'sell_price': 0,
                    'buy_cost': buy['price'] * buy['remaining_qty'],
                    'sell_proceeds': 0,
                    'realized_pnl': 0,
                    'pnl_pct': 0,
                    'is_loan': buy['is_loan'],
                    'loan_dt': buy['loan_dt'],
                })

        return positions

    def get_all_positions(self, year=None):
        """
        전체 또는 특정 연도의 포지션 목록 조회.

        Args:
            year: 연도 필터 (None이면 전체)

        Returns:
            list of position dict
        """
        all_activities = self.db.get_trading_activity()
        stock_codes = list(set(a['stock_code'] for a in all_activities))

        all_positions = []

        for stock_code in stock_codes:
            positions = self._match_positions_for_stock(stock_code)
            all_positions.extend(positions)

        # 연도 필터
        if year:
            start_date = f"{year}0101"
            end_date = f"{year}1231"
            filtered = []
            for pos in all_positions:
                if pos['status'] == 'CLOSED':
                    if pos['sell_date'] and start_date <= pos['sell_date'] <= end_date:
                        filtered.append(pos)
                else:
                    # OPEN 포지션은 매수일이 해당 연도 이하면 포함
                    if pos['buy_date'] and pos['buy_date'] <= end_date:
                        filtered.append(pos)
            all_positions = filtered

        # 정렬: CLOSED는 매도일 기준, OPEN은 매수일 기준 (최신순)
        all_positions.sort(
            key=lambda x: x['sell_date'] or x['buy_date'] or '',
            reverse=True
        )

        return all_positions

    def get_expense_summary(self, year):
        """
        특정 연도의 비용 요약.

        Args:
            year: 연도

        Returns:
            dict: {by_remark: [...], total_interest: float, by_month: {...}}
        """
        start_date = f"{year}0101"
        end_date = f"{year}1231"

        expenses = self.db.get_expense_log(start_date, end_date)

        # 적요별 집계
        by_remark = defaultdict(lambda: {'count': 0, 'interest': 0, 'settle': 0})
        for exp in expenses:
            remark = exp['remark'] or '기타'
            by_remark[remark]['count'] += 1
            by_remark[remark]['interest'] += exp['interest_fee']
            by_remark[remark]['settle'] += exp['settle_amt']

        # 월별 이자비용
        by_month = defaultdict(float)
        for exp in expenses:
            if exp['interest_fee'] > 0:
                month = exp['trde_dt'][:6]  # YYYYMM
                by_month[month] += exp['interest_fee']

        total_interest = sum(exp['interest_fee'] for exp in expenses)

        return {
            'by_remark': dict(by_remark),
            'total_interest': total_interest,
            'by_month': dict(by_month),
            'total_records': len(expenses)
        }

    def get_stock_contribution(self, year):
        """
        특정 연도 종목별 손익 기여도.

        Args:
            year: 연도

        Returns:
            dict: {stock_name: pnl, ...}
        """
        result = self.get_realized_pnl_by_year(year)
        positions = result['positions']

        contribution = defaultdict(float)
        for pos in positions:
            name = pos['stock_name'] or pos['stock_code']
            contribution[name] += pos['realized_pnl']

        # 정렬 (손익 기준 내림차순)
        return dict(sorted(contribution.items(), key=lambda x: x[1], reverse=True))
