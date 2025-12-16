"""
Position 데이터클래스 - 포지션 및 청산 거래 정의

FIFO 기준 손익 및 보유일수 계산
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Tuple


@dataclass
class BuyLot:
    """개별 매수 건 (FIFO 추적용)"""
    tx_id: int                  # trading_activity.t_pk
    date: str                   # 체결일 (YYYYMMDD)
    qty: int                    # 매수 수량
    remaining_qty: int          # 잔여 수량
    price: float                # 매수 단가


@dataclass
class Position:
    """통합 포지션 (동일 종목+유형+loan_dt는 하나로 관리)"""
    stock_code: str
    stock_name: str
    position_type: str          # 'CASH' 또는 'LOAN'
    loan_dt: Optional[str]      # 융자일 (LOAN인 경우, CASH는 None)

    # 수량 및 평균단가
    total_qty: int = 0
    avg_price: float = 0.0
    total_cost: float = 0.0     # 총 매수원금 (수량 * 평균단가)
    total_fee: float = 0.0      # 누적 매수 수수료

    # FIFO 추적용 (보유일수 계산)
    buy_lots: List[BuyLot] = field(default_factory=list)
    first_buy_date: Optional[str] = None

    # 융자 관련
    accumulated_interest: float = 0.0

    # 매도 추적용
    total_sold_qty: int = 0
    total_sell_amount: float = 0.0
    total_sell_fee: float = 0.0

    def add_buy(self, tx_id: int, date: str, qty: int, price: float, fee: float):
        """분할매수 시 평균단가 재계산"""
        new_cost = qty * price
        new_total_cost = self.total_cost + new_cost
        new_total_qty = self.total_qty + qty

        if new_total_qty > 0:
            self.avg_price = new_total_cost / new_total_qty

        self.total_qty = new_total_qty
        self.total_cost = new_total_cost
        self.total_fee += fee

        # FIFO 추적
        self.buy_lots.append(BuyLot(
            tx_id=tx_id,
            date=date,
            qty=qty,
            remaining_qty=qty,
            price=price
        ))

        # 최초 매수일 갱신
        if self.first_buy_date is None or date < self.first_buy_date:
            self.first_buy_date = date

    def sell(self, sell_date: str, qty: int, price: float, fee: float) -> 'ClosedTrade':
        """매도 시 FIFO 기준 손익 계산"""
        if qty > self.total_qty:
            raise ValueError(f"매도 수량({qty})이 보유 수량({self.total_qty})을 초과")

        # FIFO로 청산 lot 결정 및 원가 계산
        cost_basis, buy_fee_allocated, holding_days, first_buy_date, fifo_avg_price = self._consume_lots_fifo(sell_date, qty)

        # 손익 계산 (FIFO 기준)
        sell_amount = qty * price
        gross_pnl = sell_amount - cost_basis - buy_fee_allocated - fee

        # 잔여 포지션 업데이트
        self.total_fee -= buy_fee_allocated
        self.total_qty -= qty
        # 평균단가 재계산 (남은 lot 기준)
        remaining_cost = sum(lot.remaining_qty * lot.price for lot in self.buy_lots if lot.remaining_qty > 0)
        if self.total_qty > 0:
            self.avg_price = remaining_cost / self.total_qty
            self.total_cost = remaining_cost
        else:
            self.avg_price = 0
            self.total_cost = 0

        # 매도 추적
        self.total_sold_qty += qty
        self.total_sell_amount += sell_amount
        self.total_sell_fee += fee

        return ClosedTrade(
            stock_code=self.stock_code,
            stock_name=self.stock_name,
            position_type=self.position_type,
            loan_dt=self.loan_dt,
            avg_buy_price=fifo_avg_price,  # FIFO 평균 매수가
            cost_basis=cost_basis,
            sell_date=sell_date,
            sell_qty=qty,
            sell_price=price,
            sell_amount=sell_amount,
            sell_fee=fee,
            buy_fee_allocated=buy_fee_allocated,
            gross_pnl=gross_pnl,
            interest_cost=0.0,  # 나중에 PositionManager에서 설정
            net_pnl=gross_pnl,  # 나중에 이자 반영
            pnl_ratio=(gross_pnl / cost_basis * 100) if cost_basis > 0 else 0,
            holding_days=holding_days,
            first_buy_date=first_buy_date
        )

    def _consume_lots_fifo(self, sell_date: str, qty: int) -> Tuple[float, float, int, str, float]:
        """
        FIFO로 매수 lot 소비, 원가 및 보유일수 계산

        Returns:
            (cost_basis, buy_fee_allocated, holding_days, first_buy_date, fifo_avg_price)
        """
        remaining = qty
        total_weighted_days = 0
        total_cost = 0.0
        total_fee = 0.0
        first_buy = None

        for lot in self.buy_lots:
            if remaining <= 0:
                break
            if lot.remaining_qty <= 0:
                continue

            match_qty = min(remaining, lot.remaining_qty)

            # 원가 계산 (FIFO)
            total_cost += match_qty * lot.price

            # 보유일수 계산
            days = self._calc_holding_days(lot.date, sell_date)
            total_weighted_days += match_qty * days

            if first_buy is None or lot.date < first_buy:
                first_buy = lot.date

            lot.remaining_qty -= match_qty
            remaining -= match_qty

        # 매수 수수료 비례 배분
        if self.total_qty > 0:
            total_fee = self.total_fee * (qty / self.total_qty)

        avg_holding_days = int(total_weighted_days / qty) if qty > 0 else 0
        fifo_avg_price = total_cost / qty if qty > 0 else 0

        return total_cost, total_fee, avg_holding_days, first_buy or '', fifo_avg_price

    def _calc_holding_days(self, buy_date: str, sell_date: str) -> int:
        """보유일수 계산"""
        try:
            buy_dt = datetime.strptime(buy_date, '%Y%m%d')
            sell_dt = datetime.strptime(sell_date, '%Y%m%d')
            return (sell_dt - buy_dt).days
        except:
            return 0

    def is_fully_closed(self) -> bool:
        """완전 청산 여부"""
        return self.total_qty == 0


@dataclass
class ClosedTrade:
    """개별 매도 거래 (분할매도 시 각 매도 건별로 생성)"""
    stock_code: str
    stock_name: str
    position_type: str          # 'CASH' 또는 'LOAN'
    loan_dt: Optional[str]      # 융자일 (LOAN인 경우)

    # 매수 정보 (평균단가 기준)
    avg_buy_price: float        # 평균 매수단가
    cost_basis: float           # 원가 = 청산수량 * 평균단가

    # 매도 정보
    sell_date: str              # 매도일
    sell_qty: int               # 매도 수량
    sell_price: float           # 매도 단가
    sell_amount: float          # 매도금액 = 수량 * 단가
    sell_fee: float             # 매도 수수료+세금
    buy_fee_allocated: float    # 배분된 매수 수수료

    # 손익 계산 (평균단가 기준)
    gross_pnl: float            # 매매손익 = 매도금액 - 원가 - 수수료
    interest_cost: float        # 이자비용 (LOAN만, 비례 배분)
    net_pnl: float              # 순손익 = 매매손익 - 이자비용
    pnl_ratio: float            # 손익률 = 순손익 / 원가 × 100

    # FIFO 기반 보유일수
    holding_days: int           # 가중평균 보유일수 (FIFO 기준)
    first_buy_date: str         # 청산된 lot 중 최초 매수일

    def to_dict(self) -> dict:
        """딕셔너리 변환"""
        return {
            'stock_code': self.stock_code,
            'stock_name': self.stock_name,
            'position_type': self.position_type,
            'loan_dt': self.loan_dt,
            'avg_buy_price': self.avg_buy_price,
            'cost_basis': self.cost_basis,
            'sell_date': self.sell_date,
            'sell_qty': self.sell_qty,
            'sell_price': self.sell_price,
            'sell_amount': self.sell_amount,
            'sell_fee': self.sell_fee,
            'buy_fee_allocated': self.buy_fee_allocated,
            'gross_pnl': self.gross_pnl,
            'interest_cost': self.interest_cost,
            'net_pnl': self.net_pnl,
            'pnl_ratio': self.pnl_ratio,
            'holding_days': self.holding_days,
            'first_buy_date': self.first_buy_date,
        }


@dataclass
class ClosedPosition:
    """완전 청산된 포지션 (여러 ClosedTrade 집계)"""
    stock_code: str
    stock_name: str
    position_type: str
    loan_dt: Optional[str]

    # 집계 정보
    total_buy_qty: int          # 총 매수 수량
    total_sell_qty: int         # 총 매도 수량 (= 매수 수량)
    avg_buy_price: float        # 평균 매수단가
    avg_sell_price: float       # 평균 매도단가

    # 기간
    first_buy_date: str         # 최초 매수일
    last_sell_date: str         # 마지막 매도일
    total_holding_days: int     # 총 보유일수

    # 손익 집계
    total_gross_pnl: float      # 총 매매손익
    total_interest: float       # 총 이자비용
    total_net_pnl: float        # 총 순손익
    pnl_ratio: float            # 총 손익률

    trades: List[ClosedTrade] = field(default_factory=list)

    def to_dict(self) -> dict:
        """딕셔너리 변환"""
        return {
            'stock_code': self.stock_code,
            'stock_name': self.stock_name,
            'position_type': self.position_type,
            'loan_dt': self.loan_dt,
            'total_buy_qty': self.total_buy_qty,
            'total_sell_qty': self.total_sell_qty,
            'avg_buy_price': self.avg_buy_price,
            'avg_sell_price': self.avg_sell_price,
            'first_buy_date': self.first_buy_date,
            'last_sell_date': self.last_sell_date,
            'total_holding_days': self.total_holding_days,
            'total_gross_pnl': self.total_gross_pnl,
            'total_interest': self.total_interest,
            'total_net_pnl': self.total_net_pnl,
            'pnl_ratio': self.pnl_ratio,
            'trade_count': len(self.trades),
        }
