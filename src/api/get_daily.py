import requests
import time
from src.api.auth import KiwoomAuth
from src.utils.config import Config

class KiwoomAPI:
    @staticmethod
    def get_stock_list(market_type):
        """
        Get stock list.
        market_type: '0' (KOSPI), '10' (KOSDAQ)
        """
        url = f"{Config.API_BASE_URL}/api/dostk/stkinfo"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'ka10099'
        
        data = {
            "mrkt_tp": market_type
        }
        
        try:
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            return response.json().get('list', [])
        except Exception as e:
            print(f"Error fetching stock list for market {market_type}: {e}")
            return []

    @staticmethod
    def get_daily_chart(stock_code, base_date):
        """
        Get daily chart data.
        stock_code: Stock code (e.g., '005930')
        base_date: YYYYMMDD
        """
        url = f"{Config.API_BASE_URL}/api/dostk/chart"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'ka10081'
        
        data = {
            "stk_cd": stock_code,
            "base_dt": base_date,
            "upd_stkpc_tp": "1" # Adjusted price
        }
        
        try:
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            return response.json().get('stk_dt_pole_chart_qry', [])
        except Exception as e:
            print(f"Error fetching daily chart for {stock_code}: {e}")
            return []

    @staticmethod
    def get_full_daily_chart(stock_code, base_date):
        """
        Get ALL daily chart data (pagination).
        stock_code: Stock code (e.g., '005930')
        base_date: YYYYMMDD (usually today)
        """
        url = f"{Config.API_BASE_URL}/api/dostk/chart"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'ka10081'
        
        data = {
            "stk_cd": stock_code,
            "base_dt": base_date,
            "upd_stkpc_tp": "1" # Adjusted price
        }
        
        all_data = []
        
        try:
            while True:
                response = requests.post(url, headers=headers, json=data)
                response.raise_for_status()
                
                chart_data = response.json().get('stk_dt_pole_chart_qry', [])
                all_data.extend(chart_data)
                
                # Check for pagination
                cont_yn = response.headers.get('cont-yn', 'N')
                next_key = response.headers.get('next-key')
                
                if cont_yn == 'Y' and next_key:
                    headers['cont-yn'] = 'Y'
                    headers['next-key'] = next_key
                    time.sleep(0.1) # Small delay to be polite
                else:
                    break
                    
            return all_data
        except Exception as e:
            print(f"Error fetching full daily chart for {stock_code}: {e}")
            return []

    @staticmethod
    def get_trade_history(start_date, end_date, stock_code=""):
        """
        Get execution history (kt00015 - 위탁종합거래내역요청).
        start_date: YYYYMMDD
        end_date: YYYYMMDD
        stock_code: 종목코드 (빈칸=전체)
        """
        url = f"{Config.API_BASE_URL}/api/dostk/acnt"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'kt00015'  # 위탁종합거래내역요청 API

        data = {
            "strt_dt": start_date,        # 시작일자
            "end_dt": end_date,            # 종료일자
            "tp": "0",                     # 0:전체, 1:국내주식, 2:해외주식
            "stk_cd": "",                  # 종목코드 (빈칸=전체)
            "crnc_cd": "",                 # 통화코드 (빈칸=전체)
            "gds_tp": "0",                 # 상품유형 (0:전체)
            "frgn_stex_code": "",          # 해외거래소코드
            "dmst_stex_tp": "%"            # 국내거래소구분 (% = 전체)
        }

        all_executions = []

        try:
            print(f"[DEBUG] kt00015 API 호출 (위탁종합거래내역요청)")
            print(f"[DEBUG] 요청 데이터: {data}")

            while True:
                response = requests.post(url, headers=headers, json=data)
                response.raise_for_status()
                result = response.json()

                print(f"[DEBUG] 응답 status: {response.status_code}")
                print(f"[DEBUG] 응답 keys: {result.keys()}")

                # kt00015 응답 필드명: trst_ovrl_trde_prps_array (LIST)
                executions = result.get('trst_ovrl_trde_prps_array', [])

                print(f"[DEBUG] 거래내역 개수: {len(executions) if executions else 0}")
                if executions and len(executions) > 0:
                    print(f"[DEBUG] 첫 번째 레코드 샘플: {executions[0]}")

                all_executions.extend(executions)

                # Pagination 체크
                cont_yn = response.headers.get('cont-yn', 'N')
                next_key = response.headers.get('next-key')

                if cont_yn == 'Y' and next_key:
                    headers['cont-yn'] = 'Y'
                    headers['next-key'] = next_key
                    time.sleep(0.1)
                else:
                    break

        except Exception as e:
            print(f"Error fetching executions: {e}")
            import traceback
            traceback.print_exc()

        print(f"[DEBUG] 전체 조회 완료: 총 {len(all_executions)}건")
        return all_executions

    @staticmethod
    def get_account_balance():
        """
        Get account balance and holdings (ka10073 - 계좌잔고조회).
        Returns: dict with balance info and holdings list
        """
        url = f"{Config.API_BASE_URL}/api/dostk/acnt"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'ka10073'

        data = {}

        all_holdings = []

        try:
            while True:
                response = requests.post(url, headers=headers, json=data)
                response.raise_for_status()
                result = response.json()

                # 계좌 요약 정보
                summary = {
                    'total_eval': float(result.get('tot_evlu_amt', 0)),  # 총평가금액
                    'total_pnl': float(result.get('evlu_pfls_amt', 0)),  # 평가손익
                    'total_pnl_pct': float(result.get('evlu_pfls_rt', 0)),  # 평가손익률
                    'deposit': float(result.get('dnca_tot_amt', 0)),  # 예수금총액
                    'available': float(result.get('ord_psbl_amt', 0)),  # 주문가능금액
                }

                # 보유 종목 리스트
                holdings = result.get('acnt_bal_array', [])
                for h in holdings:
                    all_holdings.append({
                        'stock_code': h.get('stk_cd', ''),
                        'stock_name': h.get('stk_nm', ''),
                        'qty': int(h.get('hldg_qty', 0)),  # 보유수량
                        'avg_buy_price': float(h.get('avg_unpr', 0)),  # 평균매입가
                        'current_price': float(h.get('cur_prc', 0)),  # 현재가
                        'eval_amount': float(h.get('evlu_amt', 0)),  # 평가금액
                        'pnl': float(h.get('evlu_pfls_amt', 0)),  # 평가손익
                        'pnl_pct': float(h.get('evlu_pfls_rt', 0)),  # 수익률
                    })

                # Pagination 체크
                cont_yn = response.headers.get('cont-yn', 'N')
                next_key = response.headers.get('next-key')

                if cont_yn == 'Y' and next_key:
                    headers['cont-yn'] = 'Y'
                    headers['next-key'] = next_key
                    time.sleep(0.1)
                else:
                    break

            return {
                'summary': summary,
                'holdings': all_holdings
            }

        except Exception as e:
            print(f"Error fetching account balance: {e}")
            import traceback
            traceback.print_exc()
            return None

    @staticmethod
    def get_current_price(stock_code):
        """
        Get current stock price (ka10001 - 주식현재가조회).
        stock_code: Stock code (e.g., '005930')
        Returns: dict with current price info or None
        """
        url = f"{Config.API_BASE_URL}/api/dostk/stkpc"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'ka10001'

        data = {
            "stk_cd": stock_code
        }

        try:
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            result = response.json()

            # 현재가 정보 반환
            return {
                'stock_code': stock_code,
                'current_price': float(result.get('cur_prc', 0)),
                'change': float(result.get('prdy_ctrt', 0)),  # 전일대비율
                'volume': int(result.get('trde_qty', 0)),
                'stock_name': result.get('stk_nm', '')
            }
        except Exception as e:
            print(f"Error fetching current price for {stock_code}: {e}")
            return None

    @staticmethod
    def get_current_prices(stock_codes):
        """
        Get current prices for multiple stocks.
        stock_codes: list of stock codes
        Returns: dict {stock_code: price_info}
        """
        prices = {}
        for code in stock_codes:
            price_info = KiwoomAPI.get_current_price(code)
            if price_info:
                prices[code] = price_info
            time.sleep(0.05)  # API 호출 간격
        return prices

    @staticmethod
    def get_account_balance_detailed():
        """
        체결잔고요청 (kt00005) - 가장 상세한 계좌 잔고 정보.
        종목별 매입단가, 평가금액, 평가손익, 손익률 등 포함.
        Returns: dict with summary and holdings
        """
        url = f"{Config.API_BASE_URL}/api/dostk/acnt"
        headers = KiwoomAuth.get_headers()
        headers['api-id'] = 'kt00005'

        data = {
            "dmst_stex_tp": "KRX"  # KRX:한국거래소, NXT:넥스트트레이드
        }

        all_holdings = []

        try:
            print("[DEBUG] kt00005 API 호출 (체결잔고요청)")

            while True:
                response = requests.post(url, headers=headers, json=data)
                response.raise_for_status()
                result = response.json()

                print(f"[DEBUG] 응답 keys: {result.keys()}")
                print(f"[DEBUG] 전체 응답: {result}")

                # stk_cntr_remn 확인
                print(f"[DEBUG] stk_cntr_remn: {result.get('stk_cntr_remn', 'NOT FOUND')}")

                # 계좌 요약 정보 (kt00005 실제 필드명)
                summary = {
                    'deposit': float(result.get('entr', 0)),  # 예수금
                    'deposit_d1': float(result.get('entr_d1', 0)),  # 예수금D+1
                    'deposit_d2': float(result.get('entr_d2', 0)),  # 예수금D+2
                    'order_available': float(result.get('ord_alowa', 0)),  # 주문가능현금
                    'substitute': float(result.get('repl_amt', 0)),  # 대용금
                    'total_buy_amt': float(result.get('stk_buy_tot_amt', 0)),  # 주식매수총액
                    'total_eval_amt': float(result.get('evlt_amt_tot', 0)),  # 평가금액합계
                    'total_eval_pnl': float(result.get('tot_pl_tot', 0)),  # 총손익합계
                    'total_pnl_rate': float(result.get('tot_pl_rt', 0)),  # 총손익률
                }

                # 보유 종목 리스트 (stk_cntr_remn: 종목별체결잔고 LIST)
                holdings = result.get('stk_cntr_remn', [])

                for h in holdings:
                    # 문자열을 숫자로 변환 (API가 문자열로 반환)
                    def to_float(val):
                        try:
                            return float(val) if val else 0
                        except:
                            return 0

                    def to_int(val):
                        try:
                            return int(float(val)) if val else 0
                        except:
                            return 0

                    all_holdings.append({
                        'stock_code': h.get('stk_cd', ''),  # 종목번호
                        'stock_name': h.get('stk_nm', ''),  # 종목명
                        'qty': to_int(h.get('cur_qty', 0)),  # 현재잔고
                        'buy_price': to_float(h.get('buy_uv', 0)),  # 매입단가
                        'current_price': to_float(h.get('cur_prc', 0)),  # 현재가
                        'buy_amt': to_float(h.get('pur_amt', 0)),  # 매입금액
                        'eval_amt': to_float(h.get('evlt_amt', 0)),  # 평가금액
                        'eval_pnl': to_float(h.get('evltv_prft', 0)),  # 평가손익
                        'pnl_rate': to_float(h.get('pl_rt', 0)),  # 손익률
                    })

                # Pagination 체크
                cont_yn = response.headers.get('cont-yn', 'N')
                next_key = response.headers.get('next-key')

                if cont_yn == 'Y' and next_key:
                    headers['cont-yn'] = 'Y'
                    headers['next-key'] = next_key
                    time.sleep(0.1)
                else:
                    break

            print(f"[DEBUG] kt00005 조회 완료: 보유종목 {len(all_holdings)}개")

            return {
                'summary': summary,
                'holdings': all_holdings
            }

        except Exception as e:
            print(f"Error fetching detailed balance (kt00005): {e}")
            import traceback
            traceback.print_exc()
            return None
