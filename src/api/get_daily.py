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
