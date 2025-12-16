import pandas as pd
from datetime import datetime, date

class TradeStats:
    """트레이딩 통계 계산 클래스"""

    @staticmethod
    def calculate_statistics(positions, unrealized_pnl=None):
        """
        전체 포지션 데이터를 받아서 통계 계산

        Args:
            positions: TradeGrouper.group_by_position()의 반환값 (list of dict)
            unrealized_pnl: 미실현 평가손익 (계좌 잔고 API에서 가져온 값, 선택사항)

        Returns:
            dict: 계산된 통계 데이터
        """
        if not positions:
            return {
                'total_pnl': 0,
                'total_pnl_pct': 0,
                'win_rate': 0,
                'avg_rr': 0,
                'total_trades': 0,
                'closed_trades': 0,
                'open_trades': 0,
                'hourly_performance': {},
                'stock_contribution': {},
                'pnl_distribution': [],
                'unrealized_pnl': unrealized_pnl or 0
            }

        df = pd.DataFrame(positions)

        # 청산된 포지션만 필터링 (통계 계산용)
        closed_df = df[df['status'] == 'CLOSED'].copy()

        # 1. 총 손익 계산
        total_pnl = closed_df['pnl'].sum() if not closed_df.empty else 0
        total_investment = closed_df['initial_investment'].sum() if not closed_df.empty else 0
        total_pnl_pct = (total_pnl / total_investment * 100) if total_investment > 0 else 0

        # 2. 승률 계산
        winning_trades = len(closed_df[closed_df['pnl'] > 0])
        total_closed = len(closed_df)
        win_rate = (winning_trades / total_closed * 100) if total_closed > 0 else 0

        # 3. 평균 손익비 계산
        wins = closed_df[closed_df['pnl'] > 0]['pnl']
        losses = closed_df[closed_df['pnl'] < 0]['pnl'].abs()
        avg_win = wins.mean() if len(wins) > 0 else 0
        avg_loss = losses.mean() if len(losses) > 0 else 1  # 0으로 나누기 방지
        avg_rr = avg_win / avg_loss if avg_loss > 0 else 0

        # 4. Equity Curve (누적 손익 곡선) - 미실현 손익 포함
        equity_curve = TradeStats._calculate_equity_curve(closed_df, unrealized_pnl)

        # 5. Win/Loss Histogram (손익 분포 히스토그램)
        win_loss_histogram = TradeStats._calculate_win_loss_histogram(closed_df)

        # 6. Win/Loss Metrics (승률, 손익비, Profit Factor)
        win_loss_metrics = TradeStats._calculate_win_loss_metrics(closed_df)

        # 7. 종목별 기여도
        stock_contribution = TradeStats._calculate_stock_contribution(closed_df)

        return {
            'total_pnl': total_pnl,
            'total_pnl_pct': total_pnl_pct,
            'win_rate': win_rate,
            'avg_rr': avg_rr,
            'total_trades': len(df),
            'closed_trades': len(closed_df),
            'open_trades': len(df[df['status'] == 'OPEN']),
            'equity_curve': equity_curve,
            'win_loss_histogram': win_loss_histogram,
            'win_loss_metrics': win_loss_metrics,
            'stock_contribution': stock_contribution,
            'unrealized_pnl': unrealized_pnl or 0
        }

    @staticmethod
    def _calculate_equity_curve(closed_df, unrealized_pnl=None):
        """
        일별 누적 손익 곡선 계산
        오늘 날짜에 미실현 평가손익을 추가하여 총 손익 표시

        Args:
            closed_df: 청산된 포지션 DataFrame
            unrealized_pnl: 미실현 평가손익 (계좌 잔고에서 가져온 값)

        Returns: {'dates': [...], 'cumulative_pnl': [...], 'has_unrealized': bool}
        """
        def format_date(date_str):
            if isinstance(date_str, str) and len(date_str) == 8:
                return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
            return date_str

        if closed_df.empty or 'exit_date' not in closed_df.columns:
            # 실현손익이 없어도 미실현 손익이 있으면 오늘 날짜로 표시
            if unrealized_pnl and unrealized_pnl != 0:
                today = date.today().strftime("%Y-%m-%d")
                return {
                    'dates': [today],
                    'cumulative_pnl': [unrealized_pnl],
                    'has_unrealized': True
                }
            return {'dates': [], 'cumulative_pnl': [], 'has_unrealized': False}

        # exit_date 기준으로 정렬
        df_sorted = closed_df.sort_values('exit_date').copy()

        # 날짜별 손익 합산
        daily_pnl = df_sorted.groupby('exit_date')['pnl'].sum().reset_index()
        daily_pnl['cumulative_pnl'] = daily_pnl['pnl'].cumsum()

        formatted_dates = [format_date(d) for d in daily_pnl['exit_date'].tolist()]
        cumulative_values = daily_pnl['cumulative_pnl'].tolist()

        has_unrealized = False

        # 미실현 손익이 있으면 오늘 날짜에 추가
        if unrealized_pnl and unrealized_pnl != 0:
            today = date.today().strftime("%Y-%m-%d")
            last_realized_pnl = cumulative_values[-1] if cumulative_values else 0

            # 오늘이 마지막 날짜와 같으면 값만 업데이트, 다르면 새 포인트 추가
            if formatted_dates and formatted_dates[-1] == today:
                # 오늘 이미 실현손익이 있는 경우: 미실현 손익 추가
                cumulative_values[-1] = last_realized_pnl + unrealized_pnl
            else:
                # 오늘 실현손익이 없는 경우: 새로운 데이터 포인트 추가
                formatted_dates.append(today)
                cumulative_values.append(last_realized_pnl + unrealized_pnl)

            has_unrealized = True

        return {
            'dates': formatted_dates,
            'cumulative_pnl': cumulative_values,
            'has_unrealized': has_unrealized
        }

    @staticmethod
    def _calculate_win_loss_histogram(closed_df):
        """
        손익 히스토그램 데이터 계산
        Returns: {'pnl_pct': [각 거래의 손익률]}
        """
        if closed_df.empty or 'pnl_pct' not in closed_df.columns:
            return {'pnl_pct': []}

        return {
            'pnl_pct': closed_df['pnl_pct'].tolist()
        }

    @staticmethod
    def _calculate_win_loss_metrics(closed_df):
        """
        승률, 평균 손익비, Profit Factor 계산
        Returns: {
            'win_rate': float,
            'avg_win': float,
            'avg_loss': float,
            'reward_risk_ratio': float,
            'profit_factor': float
        }
        """
        if closed_df.empty:
            return {
                'win_rate': 0,
                'avg_win': 0,
                'avg_loss': 0,
                'reward_risk_ratio': 0,
                'profit_factor': 0
            }

        # 승률 계산
        winning_trades = len(closed_df[closed_df['pnl'] > 0])
        total_trades = len(closed_df)
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0

        # 평균 수익/손실 계산
        wins = closed_df[closed_df['pnl'] > 0]['pnl']
        losses = closed_df[closed_df['pnl'] < 0]['pnl'].abs()
        avg_win = wins.mean() if len(wins) > 0 else 0
        avg_loss = losses.mean() if len(losses) > 0 else 0

        # 손익비 계산
        reward_risk_ratio = (avg_win / avg_loss) if avg_loss > 0 else 0

        # Profit Factor 계산 (총 이익 / 총 손실)
        total_profit = wins.sum() if len(wins) > 0 else 0
        total_loss = losses.sum() if len(losses) > 0 else 0
        profit_factor = (total_profit / total_loss) if total_loss > 0 else 0

        return {
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'reward_risk_ratio': reward_risk_ratio,
            'profit_factor': profit_factor
        }

    @staticmethod
    def _calculate_stock_contribution(closed_df):
        """종목별 손익 기여도 계산"""
        if closed_df.empty:
            return {}

        stock_pnl = closed_df.groupby('stock_name')['pnl'].sum().sort_values(ascending=False)

        # 상위 5개 종목 + 기타
        top_stocks = stock_pnl.head(5).to_dict()

        if len(stock_pnl) > 5:
            others_sum = stock_pnl.iloc[5:].sum()
            if others_sum != 0:
                top_stocks['기타'] = others_sum

        return top_stocks
