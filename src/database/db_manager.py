import sqlite3
import os
from datetime import datetime

class DBManager:
    def __init__(self, db_path="data/trades.db"):
        self.db_path = db_path
        self._ensure_data_dir()
        self.init_db()

    def _ensure_data_dir(self):
        directory = os.path.dirname(self.db_path)
        if directory and not os.path.exists(directory):
            os.makedirs(directory)

    def get_connection(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        conn = self.get_connection()
        cursor = conn.cursor()

        # Drop old tables
        cursor.execute('DROP TABLE IF EXISTS trades')
        cursor.execute('DROP TABLE IF EXISTS order_executions')

        # New table: trade_executions (kt00015 API 기반)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trade_executions (
                execution_id TEXT PRIMARY KEY,
                trde_dt TEXT NOT NULL,
                cntr_dt TEXT,
                trde_no TEXT NOT NULL,
                trde_kind_nm TEXT,
                rmrk_nm TEXT,
                io_tp TEXT,
                io_tp_nm TEXT,
                stk_cd TEXT,
                stk_nm TEXT,
                trde_qty_jwa_cnt INTEGER,
                trde_unit REAL,
                trde_amt REAL,
                cmsn REAL DEFAULT 0,
                fc_cmsn REAL DEFAULT 0,
                fc_trde_tax REAL DEFAULT 0,
                trde_agri_tax REAL DEFAULT 0,
                tax_sum_cmsn REAL DEFAULT 0,
                proc_tm TEXT,
                orig_deal_no TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Legacy compatibility table (기존 코드 호환용)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS order_executions (
                execution_id TEXT PRIMARY KEY,
                ord_dt TEXT,
                ord_gno_brno TEXT,
                ord_no TEXT,
                orgn_ord_no TEXT,
                sll_by_dv_cd TEXT,
                sll_by_dv_cd_nm TEXT,
                rvo_ord_dv_cd TEXT,
                ord_stt_cd TEXT,
                ord_stt_nm TEXT,
                stk_cd TEXT,
                stk_nm TEXT,
                ord_qty INTEGER,
                ord_unpr REAL,
                ctr_qty INTEGER,
                ctr_unpr REAL,
                ctr_dt TEXT,
                ctr_no TEXT,
                ctr_tm TEXT,
                cmsn REAL DEFAULT 0,
                tax REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Journal table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS journal (
                journal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_id TEXT,
                strategy TEXT,
                emotion TEXT,
                memo TEXT,
                created_at TEXT,
                FOREIGN KEY (trade_id) REFERENCES trades (trade_id)
            )
        ''')

        # Tags table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tags (
                tag_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                type TEXT
            )
        ''')

        # Journal-Tags mapping
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS journal_tags (
                journal_id INTEGER,
                tag_id INTEGER,
                FOREIGN KEY (journal_id) REFERENCES journal (journal_id),
                FOREIGN KEY (tag_id) REFERENCES tags (tag_id),
                PRIMARY KEY (journal_id, tag_id)
            )
        ''')

        # Stock Info table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stock_info (
                code TEXT PRIMARY KEY,
                name TEXT,
                market TEXT
            )
        ''')

        # Daily Candles table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_candles (
                code TEXT,
                date TEXT,
                open INTEGER,
                high INTEGER,
                low INTEGER,
                close INTEGER,
                volume INTEGER,
                PRIMARY KEY (code, date),
                FOREIGN KEY (code) REFERENCES stock_info (code)
            )
        ''')

        # Trade Ledger table (kt00015 원장 - 모든 필드 저장)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trade_ledger (
                ledger_pk INTEGER PRIMARY KEY AUTOINCREMENT,
                account_no TEXT,
                trde_dt TEXT NOT NULL,
                trde_no TEXT NOT NULL,
                proc_tm TEXT,
                trde_kind_nm TEXT,
                rmrk_nm TEXT,
                crd_deal_tp_nm TEXT,
                io_tp TEXT,
                io_tp_nm TEXT,
                stk_cd TEXT,
                stk_nm TEXT,
                trde_qty_jwa_cnt INTEGER,
                trde_unit REAL,
                trde_amt REAL,
                exct_amt REAL,
                trde_ocr_tp TEXT,
                cmsn REAL DEFAULT 0,
                trde_agri_tax REAL DEFAULT 0,
                tax_sum_cmsn REAL DEFAULT 0,
                int_ls_usfe REAL DEFAULT 0,
                loan_amt_rpya REAL DEFAULT 0,
                loan_dt TEXT,
                entra_remn REAL,
                cntr_dt TEXT,
                orig_deal_no TEXT,
                mdia_tp_nm TEXT,
                prcsr TEXT,
                proc_brch TEXT,
                crnc_cd TEXT,
                isin_cd TEXT,
                stex_cd TEXT,
                stex_nm TEXT,
                dly_sum REAL DEFAULT 0,
                rpy_diffa REAL DEFAULT 0,
                incm_resi_tax REAL DEFAULT 0,
                vlbl_nowrm TEXT,
                uncl_ocr TEXT,
                rpym_sum TEXT,
                rcpy_no TEXT,
                trde_stle TEXT,
                txon_base_pric TEXT,
                trde_prtc_tp TEXT,
                rcpmnyer TEXT,
                fc_trde_amt REAL DEFAULT 0,
                fc_exct_amt REAL DEFAULT 0,
                fc_cmsn REAL DEFAULT 0,
                fc_trde_tax REAL DEFAULT 0,
                fc_entra REAL DEFAULT 0,
                fc_dly_sum REAL DEFAULT 0,
                fc_uncl_ocr REAL DEFAULT 0,
                frgn_pay_txam REAL DEFAULT 0,
                rpym_sum_fr TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(trde_dt, trde_no)
            )
        ''')

        # trade_ledger 인덱스
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_ledger_trde_dt ON trade_ledger(trde_dt)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_ledger_stk_cd ON trade_ledger(stk_cd)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_ledger_account ON trade_ledger(account_no)')

        # Trading Activity 테이블 (매매 활동 - trde_ocr_tp='9'인 거래만)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trading_activity (
                t_pk INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_no TEXT NOT NULL,
                trde_dt TEXT NOT NULL,
                stock_code TEXT NOT NULL,
                stock_name TEXT,
                contract_dt TEXT,
                in_out_tp TEXT,
                trade_qty INTEGER,
                trade_unit_price REAL,
                trade_amt REAL,
                loan_dt TEXT,
                loan_repay_amt REAL DEFAULT 0,
                cmsn_tax_sum REAL DEFAULT 0,
                interest_fee REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(trde_dt, trade_no)
            )
        ''')

        # interest_fee 컬럼 추가 (기존 테이블 마이그레이션)
        try:
            cursor.execute('ALTER TABLE trading_activity ADD COLUMN interest_fee REAL DEFAULT 0')
        except:
            pass  # 이미 컬럼이 존재하면 무시

        # trading_activity 인덱스
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_activity_trde_dt ON trading_activity(trde_dt)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_activity_stock_code ON trading_activity(stock_code)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_activity_contract_dt ON trading_activity(contract_dt)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_activity_loan_dt ON trading_activity(loan_dt)')

        # Expense Log 테이블 (비용/입출금 - trde_ocr_tp='1'인 거래만)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS expense_log (
                e_pk INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_no TEXT NOT NULL,
                trde_dt TEXT NOT NULL,
                stock_code TEXT,
                stock_name TEXT,
                remark TEXT,
                interest_fee REAL DEFAULT 0,
                settle_amt REAL DEFAULT 0,
                loan_dt TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(trde_dt, trade_no)
            )
        ''')

        # expense_log 인덱스
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_expense_trde_dt ON expense_log(trde_dt)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_expense_loan_dt ON expense_log(loan_dt)')

        conn.commit()
        conn.close()

    def save_trade_execution(self, trade_data):
        """
        Save a single trade execution record to trade_executions table (kt00015 API).
        trade_data: dict containing kt00015 API response fields
        Returns: (success: bool, is_duplicate: bool)
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            execution_id = f"{trade_data.get('trde_no', '')}_{trade_data.get('trde_dt', '')}"

            # 중복 체크
            cursor.execute('SELECT execution_id FROM trade_executions WHERE execution_id = ?', (execution_id,))
            is_duplicate = cursor.fetchone() is not None

            # Handle empty strings in numeric fields
            def safe_int(value, default='0'):
                s = str(value).replace(',', '').strip()
                return int(s) if s else int(default)

            def safe_float(value, default='0'):
                s = str(value).replace(',', '').strip()
                return float(s) if s else float(default)

            cursor.execute('''
                INSERT OR IGNORE INTO trade_executions
                (execution_id, trde_dt, cntr_dt, trde_no, trde_kind_nm, rmrk_nm,
                 io_tp, io_tp_nm, stk_cd, stk_nm,
                 trde_qty_jwa_cnt, trde_unit, trde_amt,
                 cmsn, fc_cmsn, fc_trde_tax, trde_agri_tax, tax_sum_cmsn,
                 proc_tm, orig_deal_no)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                execution_id,
                trade_data.get('trde_dt', ''),
                trade_data.get('cntr_dt', ''),
                trade_data.get('trde_no', ''),
                trade_data.get('trde_kind_nm', ''),
                trade_data.get('rmrk_nm', ''),
                trade_data.get('io_tp', ''),
                trade_data.get('io_tp_nm', ''),
                trade_data.get('stk_cd', ''),
                trade_data.get('stk_nm', ''),
                safe_int(trade_data.get('trde_qty_jwa_cnt', '0')),
                safe_float(trade_data.get('trde_unit', '0')),
                safe_float(trade_data.get('trde_amt', '0')),
                safe_float(trade_data.get('cmsn', '0')),
                safe_float(trade_data.get('fc_cmsn', '0')),
                safe_float(trade_data.get('fc_trde_tax', '0')),
                safe_float(trade_data.get('trde_agri_tax', '0')),
                safe_float(trade_data.get('tax_sum_cmsn', '0')),
                trade_data.get('proc_tm', ''),
                trade_data.get('orig_deal_no', '')
            ))
            conn.commit()
            return True, is_duplicate
        except Exception as e:
            print(f"Error saving trade execution: {e}")
            import traceback
            traceback.print_exc()
            return False, False
        finally:
            conn.close()

    def get_latest_trade_date(self):
        """
        Get the most recent trade date from trade_executions table.
        Returns: str (YYYYMMDD format) or None if no data
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute('''
                SELECT MAX(trde_dt) FROM trade_executions
            ''')
            result = cursor.fetchone()
            return result[0] if result and result[0] else None
        finally:
            conn.close()

    def save_execution(self, exec_data):
        """
        Save a single order execution record (legacy compatibility).
        exec_data: dict containing execution details
        Returns: (success: bool, is_duplicate: bool)
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            # 중복 체크
            cursor.execute('SELECT execution_id FROM order_executions WHERE execution_id = ?', (exec_data['execution_id'],))
            is_duplicate = cursor.fetchone() is not None

            cursor.execute('''
                INSERT OR IGNORE INTO order_executions
                (execution_id, ord_dt, ord_gno_brno, ord_no, orgn_ord_no,
                 sll_by_dv_cd, sll_by_dv_cd_nm, rvo_ord_dv_cd,
                 ord_stt_cd, ord_stt_nm, stk_cd, stk_nm,
                 ord_qty, ord_unpr, ctr_qty, ctr_unpr,
                 ctr_dt, ctr_no, ctr_tm, cmsn, tax)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                exec_data['execution_id'],
                exec_data.get('ord_dt', ''),
                exec_data.get('ord_gno_brno', ''),
                exec_data.get('ord_no', ''),
                exec_data.get('orgn_ord_no', ''),
                exec_data.get('sll_by_dv_cd', ''),
                exec_data.get('sll_by_dv_cd_nm', ''),
                exec_data.get('rvo_ord_dv_cd', ''),
                exec_data.get('ord_stt_cd', ''),
                exec_data.get('ord_stt_nm', ''),
                exec_data.get('stk_cd', ''),
                exec_data.get('stk_nm', ''),
                exec_data.get('ord_qty', 0),
                exec_data.get('ord_unpr', 0),
                exec_data.get('ctr_qty', 0),
                exec_data.get('ctr_unpr', 0),
                exec_data.get('ctr_dt', ''),
                exec_data.get('ctr_no', ''),
                exec_data.get('ctr_tm', ''),
                exec_data.get('cmsn', 0),
                exec_data.get('tax', 0)
            ))
            conn.commit()
            return True, is_duplicate
        except Exception as e:
            print(f"Error saving execution: {e}")
            return False, False
        finally:
            conn.close()

    def get_trade_executions(self, start_date=None, end_date=None, only_filled=True, legacy_format=False):
        """
        Get trade executions from trade_executions table (kt00015 API).
        only_filled: If True, return only filled trades (trde_qty_jwa_cnt > 0)
        legacy_format: If True, map kt00015 fields to legacy field names for compatibility
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM trade_executions"
        params = []
        conditions = []

        if only_filled:
            conditions.append("trde_amt != 0")

        if start_date and end_date:
            conditions.append("trde_dt BETWEEN ? AND ?")
            params.extend([start_date, end_date])

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY trde_dt DESC, proc_tm DESC"

        cursor.execute(query, params)
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            trade_dict = dict(zip(columns, row))

            # Legacy format mapping for compatibility with trade_grouper
            if legacy_format:
                trade_dict['ctr_dt'] = trade_dict['trde_dt']
                trade_dict['ctr_tm'] = trade_dict['proc_tm']
                trade_dict['ctr_no'] = trade_dict['trde_no']
                trade_dict['sll_by_dv_cd_nm'] = trade_dict['io_tp_nm']
                trade_dict['ctr_qty'] = trade_dict['trde_qty_jwa_cnt']
                trade_dict['ctr_unpr'] = trade_dict['trde_unit']
                trade_dict['cmsn'] = trade_dict['cmsn']
                # 세금: fc_trde_tax(거래세) + trde_agri_tax(농특세)
                trade_dict['tax'] = trade_dict['fc_trde_tax'] + trade_dict['trde_agri_tax']
                # io_tp 필드도 포함 (매수/매도 구분용)
                trade_dict['io_tp'] = trade_dict['io_tp']

            results.append(trade_dict)

        conn.close()
        return results

    def get_executions(self, start_date=None, end_date=None, only_filled=True):
        """
        Get order executions from DB (legacy compatibility).
        only_filled: If True, return only filled orders (ctr_qty > 0)
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM order_executions"
        params = []
        conditions = []

        if only_filled:
            conditions.append("ctr_qty > 0")

        if start_date and end_date:
            conditions.append("ctr_dt BETWEEN ? AND ?")
            params.extend([start_date, end_date])

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY ctr_dt DESC, ctr_tm DESC"

        cursor.execute(query, params)
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))

        conn.close()
        return results

    # 하위 호환성을 위한 별칭
    def get_trades(self, start_date=None, end_date=None):
        """Alias for get_executions (backward compatibility)"""
        return self.get_executions(start_date, end_date)

    def save_stock_info(self, stock_list):
        """
        Bulk save stock information.
        stock_list: list of dicts [{'code': '...', 'name': '...', 'market': '...'}, ...]
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.executemany('''
                INSERT OR REPLACE INTO stock_info (code, name, market)
                VALUES (:code, :name, :market)
            ''', stock_list)
            conn.commit()
            return True
        except Exception as e:
            print(f"Error saving stock info: {e}")
            return False
        finally:
            conn.close()

    def save_daily_candles(self, candles):
        """
        Bulk save daily candle data.
        candles: list of dicts [{'code': '...', 'date': '...', 'open': ..., ...}, ...]
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.executemany('''
                INSERT OR IGNORE INTO daily_candles
                (code, date, open, high, low, close, volume)
                VALUES (:code, :date, :open, :high, :low, :close, :volume)
            ''', candles)
            conn.commit()
            return True
        except Exception as e:
            print(f"Error saving daily candles: {e}")
            return False
        finally:
            conn.close()

    # ============================================================
    # Trade Ledger (kt00015 원장) 관련 함수
    # ============================================================

    def _safe_int(self, value):
        """문자열을 정수로 안전하게 변환"""
        if value is None:
            return 0
        s = str(value).replace(',', '').strip()
        try:
            return int(s) if s else 0
        except ValueError:
            return 0

    def _safe_float(self, value):
        """문자열을 실수로 안전하게 변환"""
        if value is None:
            return 0.0
        s = str(value).replace(',', '').strip()
        try:
            return float(s) if s else 0.0
        except ValueError:
            return 0.0

    def save_trade_ledger(self, trade_data, account_no=None):
        """
        kt00015 API 응답의 단건 거래 데이터를 trade_ledger 테이블에 저장.
        trde_ocr_tp='9'(매매)인 경우 trading_activity 테이블에도 동시 저장.
        trade_data: dict (trst_ovrl_trde_prps_array의 한 요소)
        account_no: str (계좌번호, 응답의 acnt_no)
        Returns: (success: bool, is_duplicate: bool)
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            # 중복 체크
            trde_dt = trade_data.get('trde_dt', '')
            trde_no = trade_data.get('trde_no', '')
            cursor.execute(
                'SELECT ledger_pk FROM trade_ledger WHERE trde_dt = ? AND trde_no = ?',
                (trde_dt, trde_no)
            )
            is_duplicate = cursor.fetchone() is not None

            if is_duplicate:
                conn.close()
                # 원장은 중복이어도 파생 테이블에는 저장 시도 (별도 중복 체크)
                trde_ocr_tp = trade_data.get('trde_ocr_tp', '')
                if trde_ocr_tp == '9':
                    self.save_trading_activity(trade_data)
                elif trde_ocr_tp == '1':
                    self.save_expense_log(trade_data)
                return True, True

            cursor.execute('''
                INSERT INTO trade_ledger (
                    account_no, trde_dt, trde_no, proc_tm, trde_kind_nm, rmrk_nm,
                    crd_deal_tp_nm, io_tp, io_tp_nm, stk_cd, stk_nm,
                    trde_qty_jwa_cnt, trde_unit, trde_amt, exct_amt, trde_ocr_tp,
                    cmsn, trde_agri_tax, tax_sum_cmsn, int_ls_usfe, loan_amt_rpya,
                    loan_dt, entra_remn, cntr_dt, orig_deal_no, mdia_tp_nm,
                    prcsr, proc_brch, crnc_cd, isin_cd, stex_cd, stex_nm,
                    dly_sum, rpy_diffa, incm_resi_tax, vlbl_nowrm, uncl_ocr,
                    rpym_sum, rcpy_no, trde_stle, txon_base_pric, trde_prtc_tp,
                    rcpmnyer, fc_trde_amt, fc_exct_amt, fc_cmsn, fc_trde_tax,
                    fc_entra, fc_dly_sum, fc_uncl_ocr, frgn_pay_txam, rpym_sum_fr
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
            ''', (
                account_no,
                trde_dt,
                trde_no,
                trade_data.get('proc_tm', ''),
                trade_data.get('trde_kind_nm', ''),
                trade_data.get('rmrk_nm', ''),
                trade_data.get('crd_deal_tp_nm', ''),
                trade_data.get('io_tp', ''),
                trade_data.get('io_tp_nm', ''),
                trade_data.get('stk_cd', ''),
                trade_data.get('stk_nm', ''),
                self._safe_int(trade_data.get('trde_qty_jwa_cnt', '0')),
                self._safe_float(trade_data.get('trde_unit', '0')),
                self._safe_float(trade_data.get('trde_amt', '0')),
                self._safe_float(trade_data.get('exct_amt', '0')),
                trade_data.get('trde_ocr_tp', ''),
                self._safe_float(trade_data.get('cmsn', '0')),
                self._safe_float(trade_data.get('trde_agri_tax', '0')),
                self._safe_float(trade_data.get('tax_sum_cmsn', '0')),
                self._safe_float(trade_data.get('int_ls_usfe', '0')),
                self._safe_float(trade_data.get('loan_amt_rpya', '0')),
                trade_data.get('loan_dt', ''),
                self._safe_float(trade_data.get('entra_remn', '0')),
                trade_data.get('cntr_dt', ''),
                trade_data.get('orig_deal_no', ''),
                trade_data.get('mdia_tp_nm', ''),
                trade_data.get('prcsr', ''),
                trade_data.get('proc_brch', ''),
                trade_data.get('crnc_cd', ''),
                trade_data.get('isin_cd', ''),
                trade_data.get('stex_cd', ''),
                trade_data.get('stex_nm', ''),
                self._safe_float(trade_data.get('dly_sum', '0')),
                self._safe_float(trade_data.get('rpy_diffa', '0')),
                self._safe_float(trade_data.get('incm_resi_tax', '0')),
                trade_data.get('vlbl_nowrm', ''),
                trade_data.get('uncl_ocr', ''),
                trade_data.get('rpym_sum', ''),
                trade_data.get('rcpy_no', ''),
                trade_data.get('trde_stle', ''),
                trade_data.get('txon_base_pric', ''),
                trade_data.get('trde_prtc_tp', ''),
                trade_data.get('rcpmnyer', ''),
                self._safe_float(trade_data.get('fc_trde_amt', '0')),
                self._safe_float(trade_data.get('fc_exct_amt', '0')),
                self._safe_float(trade_data.get('fc_cmsn', '0')),
                self._safe_float(trade_data.get('fc_trde_tax', '0')),
                self._safe_float(trade_data.get('fc_entra', '0')),
                self._safe_float(trade_data.get('fc_dly_sum', '0')),
                self._safe_float(trade_data.get('fc_uncl_ocr', '0')),
                self._safe_float(trade_data.get('frgn_pay_txam', '0')),
                trade_data.get('rpym_sum_fr', '')
            ))
            conn.commit()
            conn.close()

            # 파생 테이블에 저장
            trde_ocr_tp = trade_data.get('trde_ocr_tp', '')
            if trde_ocr_tp == '9':
                self.save_trading_activity(trade_data)
            elif trde_ocr_tp == '1':
                self.save_expense_log(trade_data)

            return True, False
        except Exception as e:
            print(f"Error saving trade ledger: {e}")
            import traceback
            traceback.print_exc()
            return False, False
        finally:
            if conn:
                try:
                    conn.close()
                except:
                    pass

    def save_trade_ledger_batch(self, trades, account_no=None):
        """
        kt00015 API 응답의 거래 데이터를 배치로 저장.
        trades: list of dict (trst_ovrl_trde_prps_array)
        account_no: str (계좌번호)
        Returns: (saved_count: int, duplicate_count: int)
        """
        saved_count = 0
        duplicate_count = 0

        for trade in trades:
            success, is_dup = self.save_trade_ledger(trade, account_no)
            if success:
                if is_dup:
                    duplicate_count += 1
                else:
                    saved_count += 1

        return saved_count, duplicate_count

    def get_trade_ledger(self, start_date=None, end_date=None, stk_cd=None, trde_kind=None):
        """
        trade_ledger 테이블에서 거래 내역 조회.
        start_date: YYYYMMDD (시작일)
        end_date: YYYYMMDD (종료일)
        stk_cd: 종목코드 필터
        trde_kind: 거래종류명 필터 (입출금, 매매 등)
        Returns: list of dict
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM trade_ledger"
        params = []
        conditions = []

        if start_date and end_date:
            conditions.append("trde_dt BETWEEN ? AND ?")
            params.extend([start_date, end_date])

        if stk_cd:
            conditions.append("stk_cd = ?")
            params.append(stk_cd)

        if trde_kind:
            conditions.append("trde_kind_nm = ?")
            params.append(trde_kind)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY trde_dt DESC, trde_no DESC"

        cursor.execute(query, params)
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))

        conn.close()
        return results

    def get_trade_ledger_latest_date(self):
        """
        trade_ledger 테이블에서 가장 최근 거래일 조회.
        Returns: str (YYYYMMDD) or None
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute('SELECT MAX(trde_dt) FROM trade_ledger')
            result = cursor.fetchone()
            return result[0] if result and result[0] else None
        finally:
            conn.close()

    # ============================================================
    # Trading Activity (매매 활동) 관련 함수
    # ============================================================

    def save_trading_activity(self, trade_data):
        """
        매매 활동(trde_ocr_tp='9')을 trading_activity 테이블에 저장.
        trade_data: dict (kt00015 API 응답의 한 요소)
        Returns: (success: bool, is_duplicate: bool)
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            trde_dt = trade_data.get('trde_dt', '')
            trade_no = trade_data.get('trde_no', '')

            # 중복 체크
            cursor.execute(
                'SELECT t_pk FROM trading_activity WHERE trde_dt = ? AND trade_no = ?',
                (trde_dt, trade_no)
            )
            if cursor.fetchone() is not None:
                conn.close()
                return True, True

            cursor.execute('''
                INSERT INTO trading_activity (
                    trade_no, trde_dt, stock_code, stock_name, contract_dt,
                    in_out_tp, trade_qty, trade_unit_price, trade_amt,
                    loan_dt, loan_repay_amt, cmsn_tax_sum, interest_fee
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade_no,
                trde_dt,
                trade_data.get('stk_cd', ''),
                trade_data.get('stk_nm', ''),
                trade_data.get('cntr_dt', ''),
                trade_data.get('io_tp_nm', ''),
                self._safe_int(trade_data.get('trde_qty_jwa_cnt', '0')),
                self._safe_float(trade_data.get('trde_unit', '0')),
                self._safe_float(trade_data.get('trde_amt', '0')),
                trade_data.get('loan_dt', ''),
                self._safe_float(trade_data.get('loan_amt_rpya', '0')),
                self._safe_float(trade_data.get('tax_sum_cmsn', '0')),
                self._safe_float(trade_data.get('int_ls_usfe', '0'))
            ))
            conn.commit()
            return True, False
        except Exception as e:
            print(f"Error saving trading activity: {e}")
            import traceback
            traceback.print_exc()
            return False, False
        finally:
            conn.close()

    def get_trading_activity(self, start_date=None, end_date=None, stock_code=None, in_out_tp=None):
        """
        trading_activity 테이블에서 매매 활동 조회.
        start_date: YYYYMMDD (시작일)
        end_date: YYYYMMDD (종료일)
        stock_code: 종목코드 필터
        in_out_tp: 매수/매도 필터
        Returns: list of dict
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM trading_activity"
        params = []
        conditions = []

        if start_date and end_date:
            conditions.append("trde_dt BETWEEN ? AND ?")
            params.extend([start_date, end_date])
        elif end_date:
            conditions.append("trde_dt <= ?")
            params.append(end_date)
        elif start_date:
            conditions.append("trde_dt >= ?")
            params.append(start_date)

        if stock_code:
            conditions.append("stock_code = ?")
            params.append(stock_code)

        if in_out_tp:
            conditions.append("in_out_tp = ?")
            params.append(in_out_tp)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY trde_dt DESC, trade_no DESC"

        cursor.execute(query, params)
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))

        conn.close()
        return results

    def get_trading_activity_for_matching(self, stock_code, in_out_tp=None):
        """
        포지션 매칭을 위한 매매 활동 조회 (거래일+처리시간 기준 정렬).
        stock_code: 종목코드
        in_out_tp: '매수' 또는 '매도' (None이면 전체)
        Returns: list of dict (trde_dt, proc_tm ASC 정렬)
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM trading_activity WHERE stock_code = ?"
        params = [stock_code]

        if in_out_tp:
            query += " AND in_out_tp = ?"
            params.append(in_out_tp)

        # 체결일 + 처리시간 기준 정렬 (FIFO)
        query += " ORDER BY contract_dt ASC, proc_tm ASC, trade_no ASC"

        cursor.execute(query, params)
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))

        conn.close()
        return results

    def get_trading_activity_count(self):
        """trading_activity 테이블의 총 레코드 수 조회"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT COUNT(*) FROM trading_activity')
            result = cursor.fetchone()
            return result[0] if result else 0
        finally:
            conn.close()

    # ============================================================
    # Expense Log (비용/입출금) 관련 함수
    # ============================================================

    def save_expense_log(self, trade_data):
        """
        비용/입출금(trde_ocr_tp='1')을 expense_log 테이블에 저장.
        trade_data: dict (kt00015 API 응답의 한 요소)
        Returns: (success: bool, is_duplicate: bool)
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            trde_dt = trade_data.get('trde_dt', '')
            trade_no = trade_data.get('trde_no', '')

            # 중복 체크
            cursor.execute(
                'SELECT e_pk FROM expense_log WHERE trde_dt = ? AND trade_no = ?',
                (trde_dt, trade_no)
            )
            if cursor.fetchone() is not None:
                conn.close()
                return True, True

            cursor.execute('''
                INSERT INTO expense_log (
                    trade_no, trde_dt, stock_code, stock_name, remark,
                    interest_fee, settle_amt, loan_dt
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade_no,
                trde_dt,
                trade_data.get('stk_cd', ''),
                trade_data.get('stk_nm', ''),
                trade_data.get('rmrk_nm', ''),
                self._safe_float(trade_data.get('int_ls_usfe', '0')),
                self._safe_float(trade_data.get('exct_amt', '0')),
                trade_data.get('loan_dt', '')
            ))
            conn.commit()
            return True, False
        except Exception as e:
            print(f"Error saving expense log: {e}")
            import traceback
            traceback.print_exc()
            return False, False
        finally:
            conn.close()

    def get_expense_log(self, start_date=None, end_date=None, remark_filter=None):
        """
        expense_log 테이블에서 비용/입출금 내역 조회.
        start_date: YYYYMMDD (시작일)
        end_date: YYYYMMDD (종료일)
        remark_filter: 적요명 필터 (LIKE 검색)
        Returns: list of dict
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM expense_log"
        params = []
        conditions = []

        if start_date and end_date:
            conditions.append("trde_dt BETWEEN ? AND ?")
            params.extend([start_date, end_date])
        elif end_date:
            conditions.append("trde_dt <= ?")
            params.append(end_date)
        elif start_date:
            conditions.append("trde_dt >= ?")
            params.append(start_date)

        if remark_filter:
            conditions.append("remark LIKE ?")
            params.append(f"%{remark_filter}%")

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY trde_dt DESC, trade_no DESC"

        cursor.execute(query, params)
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))

        conn.close()
        return results

    def get_expense_log_count(self):
        """expense_log 테이블의 총 레코드 수 조회"""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('SELECT COUNT(*) FROM expense_log')
            result = cursor.fetchone()
            return result[0] if result else 0
        finally:
            conn.close()

    def get_expense_summary_by_remark(self, start_date=None, end_date=None):
        """적요별 비용 합계 조회"""
        conn = self.get_connection()
        cursor = conn.cursor()

        query = """
            SELECT remark, COUNT(*) as cnt, SUM(interest_fee) as total_interest,
                   SUM(settle_amt) as total_settle
            FROM expense_log
        """
        params = []

        if start_date and end_date:
            query += " WHERE trde_dt BETWEEN ? AND ?"
            params.extend([start_date, end_date])

        query += " GROUP BY remark ORDER BY total_interest DESC"

        cursor.execute(query, params)
        columns = [description[0] for description in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))

        conn.close()
        return results

    def migrate_interest_fee_to_trading_activity(self):
        """
        trade_ledger의 int_ls_usfe를 trading_activity의 interest_fee로 마이그레이션.
        기존 데이터에 이자비용 반영을 위해 사용.
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            # trade_ledger에서 이자가 있는 매도 거래 조회
            cursor.execute('''
                SELECT trde_dt, trde_no, int_ls_usfe
                FROM trade_ledger
                WHERE int_ls_usfe > 0 AND io_tp_nm = '매도'
            ''')
            rows = cursor.fetchall()

            updated = 0
            for row in rows:
                trde_dt, trde_no, interest = row
                cursor.execute('''
                    UPDATE trading_activity
                    SET interest_fee = ?
                    WHERE trde_dt = ? AND trade_no = ?
                ''', (interest, trde_dt, trde_no))
                if cursor.rowcount > 0:
                    updated += 1

            conn.commit()
            print(f"이자비용 마이그레이션 완료: {updated}건 업데이트")
            return updated
        except Exception as e:
            print(f"Error migrating interest fee: {e}")
            import traceback
            traceback.print_exc()
            return 0
        finally:
            conn.close()
