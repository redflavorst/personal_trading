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
                (execution_id, trde_dt, trde_no, trde_kind_nm, rmrk_nm,
                 io_tp, io_tp_nm, stk_cd, stk_nm,
                 trde_qty_jwa_cnt, trde_unit, trde_amt,
                 cmsn, fc_cmsn, fc_trde_tax, trde_agri_tax, tax_sum_cmsn,
                 proc_tm, orig_deal_no)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                execution_id,
                trade_data.get('trde_dt', ''),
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
                trade_dict['tax'] = trade_dict['fc_trde_tax']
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
