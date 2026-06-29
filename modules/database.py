import sqlite3
import pandas as pd
import os
import config
import datetime

# camera_list table operation
def add_camera(camera_mac, camera_ip, aisle=None, shelf_id=None, enable=False):
    # 若table不存在, 初始化資料庫結構
    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS camera_list
            (id INTEGER PRIMARY KEY AUTOINCREMENT,
            mac_addr TEXT,
            ip_addr TEXT,
            aisle INTEGER,
            shelf_id INTEGER,
            enable BOOL,
            status TEXT)
        '''
    )
    conn.commit()

    # 若mac_addr已經存在 -> 更新
    cursor.execute(
        '''
        UPDATE camera_list
        SET ip_addr = ?, aisle = ?, shelf_id = ?, enable = ?
        WHERE mac_addr = ?
        ''',
        (camera_ip, aisle, shelf_id, enable, camera_mac)
    )

    # 若mac_addr不存在 -> 新增
    if cursor.rowcount == 0:
        cursor.execute(
            '''
            INSERT INTO camera_list
                (mac_addr, ip_addr, aisle, shelf_id, enable, status)
            VALUES (?, ?, ?, ?, ?, ?)
            ''',
            (
                camera_mac,
                camera_ip,
                aisle,
                shelf_id,
                enable,
                "online"  # 預設狀態為 online
            )
        )
    conn.commit()
    conn.close()

def set_enable_by_camera_mac(camera_mac, enable):
    if not os.path.exists(config.CAMERA_DB_PATH):
        return

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE camera_list SET enable = ? WHERE mac_addr = ?",
            (enable, camera_mac)
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()

def update_camera_status(camera_mac, status):
    if not os.path.exists(config.CAMERA_DB_PATH):
        return

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE camera_list SET status = ? WHERE mac_addr = ?",
            (status, camera_mac)
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()

def get_cameras_info_by_enable(enable):
    if not os.path.exists(config.CAMERA_DB_PATH):
        return []

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT mac_addr, aisle, shelf_id
            FROM camera_list
            WHERE enable = ?
              AND mac_addr IS NOT NULL
            """,
            (enable,)
        )
        rows = cursor.fetchall()
        # rows為 [(mac1, aisle1, shelf1), (mac2, aisle2, shelf2), ...]
        return rows
    except Exception:
        return []
    finally:
        conn.close()

def get_camera_info_by_mac_addr(mac_addr):
    if not os.path.exists(config.CAMERA_DB_PATH):
        return []

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT aisle, shelf_id, enable
            FROM camera_list
            WHERE mac_addr = ?
            """,
            (mac_addr,)
        )
        rows = cursor.fetchone()
        # rows為 [(aisle1, shelf1, enable1), (aisle2, mac2, enable2), ...]
        return rows
    except Exception:
        return []
    finally:
        conn.close()

def get_camera_status_by_mac_addr(mac_addr):
    if not os.path.exists(config.CAMERA_DB_PATH):
        return None

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT status
            FROM camera_list
            WHERE mac_addr = ?
            """,
            (mac_addr,)
        )
        row = cursor.fetchone()
        return row[0] if row else None
    except Exception:
        return None
    finally:
        conn.close()

def get_camera_status_by_shelf_id(shelf_id):
    if not os.path.exists(config.CAMERA_DB_PATH):
        return None

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT status
            FROM camera_list
            WHERE shelf_id = ?
            """,
            (shelf_id,)
        )
        row = cursor.fetchone()
        return row[0] if row else None
    except Exception:
        return None
    finally:
        conn.close()

def get_camera_mac_addr_list():
    if not os.path.exists(config.CAMERA_DB_PATH):
        return []

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT mac_addr
            FROM camera_list
            WHERE mac_addr IS NOT NULL
            """
        )
        rows = cursor.fetchall()

        # rows為 [(mac1,), (mac2,), ...]，轉成 [mac1, mac2, ...]
        mac_addrs = [row[0] for row in rows]
        return mac_addrs
    except Exception:
        return []
    finally:
        conn.close()

def get_aisle_list():
    if not os.path.exists(config.CAMERA_DB_PATH):
        return []

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT DISTINCT aisle
            FROM camera_list
            WHERE aisle IS NOT NULL
            ORDER BY aisle
            """
        )
        rows = cursor.fetchall()

        # rows為 [(1,), (2,), ...]，轉成 [1, 2, ...]
        aisles = [row[0] for row in rows]
        return aisles
    except Exception:
        return []
    finally:
        conn.close()

def get_shelf_ids_by_aisle(aisle):
    if not os.path.exists(config.CAMERA_DB_PATH):
        return []

    conn = sqlite3.connect(config.CAMERA_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT DISTINCT shelf_id
            FROM camera_list
            WHERE aisle = ?
              AND shelf_id IS NOT NULL
            ORDER BY shelf_id
            """,
            (aisle,)
        )
        rows = cursor.fetchall()

        # rows為 [(1,), (2,), ...]，轉成 [1, 2, ...]
        shelf_ids = [row[0] for row in rows]
        return shelf_ids
    except Exception:
        return []
    finally:
        conn.close()


# inventory_history table operation
def add_shelf_records(shelf_id, timestamp, result):
    # 若table不存在, 初始化資料庫結構
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS inventory_history
            (id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            zone_id INTEGER,
            zone_name TEXT,
            product_id TEXT,
            zone_qty INTEGER,
            occ_rate REAL,
            status TEXT,
            inventory_qty INTEGER)
        """
    )
    conn.commit()
    # 將結果存入資料庫
    for data in result.values():
        cursor.execute(
            """
            INSERT INTO inventory_history
                (timestamp, zone_id, zone_name, product_id, zone_qty, occ_rate, status, inventory_qty)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                timestamp,
                data['id'],
                data['name'],
                data['product_id'],
                data['quantity'],
                data['occupancy'],
                data['status'],
                data['inventory_qty']
            )
        )
    conn.commit()
    conn.close()

def clear_shelf_records(shelf_id):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    conn = sqlite3.connect(db_path)
    conn.execute(f"DELETE FROM inventory_history")
    conn.commit();
    conn.close()

def get_shelf_records(shelf_id):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    if not os.path.exists(db_path):
        return pd.DataFrame()

    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql("SELECT * FROM inventory_history ORDER BY timestamp ASC", conn)
    except Exception:
        df = pd.DataFrame()
    conn.close()
    if not df.empty:
        # 進行資料預處理
        df['occ_rate'] = df['occ_rate'].clip(upper=1.0).round(3)
        # 新增display_time欄位
        df['display_time'] = df['timestamp'].apply(lambda x: f"{x.split('_')[1][:2]}:{x.split('_')[1][2:4]}:{x.split('_')[1][4:]}" if '_' in x else x)
        # 新增est_stock_qty欄位
        df['est_stock_qty'] = (df['zone_qty'] * df['occ_rate']).round().astype(int)
    return df

def get_shelf_records_by_timestamp(shelf_id, timestamp):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    if not os.path.exists(db_path):
        return pd.DataFrame()

    conn = sqlite3.connect(db_path)
    try:
        # 讀取指定時間點的資料
        df = pd.read_sql("SELECT * FROM inventory_history WHERE timestamp = ?", conn, params=(timestamp,))
        if not df.empty:
            # 進行資料預處理
            df['occ_rate'] = df['occ_rate'].clip(upper=1.0).round(3)
            df['display_time'] = df['timestamp'].apply(lambda x: f"{x.split('_')[1][:2]}:{x.split('_')[1][2:4]}:{x.split('_')[1][4:]}" if '_' in x else x)
            df['est_stock_qty'] = (df['zone_qty'] * df['occ_rate']).round().astype(int)
        return df
    except Exception:
        return pd.DataFrame()
    finally:
        conn.close()

def get_shelf_latest_records(shelf_id):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    if not os.path.exists(db_path):
        return pd.DataFrame()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        # 先找出最大的 timestamp
        cursor.execute("SELECT MAX(timestamp) FROM inventory_history")
        row = cursor.fetchone()
        latest_ts = row[0] if row and row[0] else None

        if latest_ts:
            # 讀取該時間點的所有貨架區域資料
            df = pd.read_sql("SELECT * FROM inventory_history WHERE timestamp = ?", conn, params=(latest_ts,))
            if not df.empty:
                # 進行資料預處理
                df['occ_rate'] = df['occ_rate'].clip(upper=1.0).round(3)
                df['display_time'] = df['timestamp'].apply(lambda x: f"{x.split('_')[1][:2]}:{x.split('_')[1][2:4]}:{x.split('_')[1][4:]}" if '_' in x else x)
                df['est_stock_qty'] = (df['zone_qty'] * df['occ_rate']).round().astype(int)
            return df
        return pd.DataFrame()
    except Exception:
        return pd.DataFrame()
    finally:
        conn.close()

def get_shelf_timestamps(shelf_id):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    if not os.path.exists(db_path):
        return []

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT DISTINCT timestamp FROM inventory_history ORDER BY timestamp DESC")
        rows = cursor.fetchall()
        # rows 為 [(ts1,), (ts2,), ...]，轉換為 [ts1, ts2, ...]
        return [row[0] for row in rows]
    except Exception:
        return []
    finally:
        conn.close()

def get_shelf_latest_timestamp(shelf_id):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    if not os.path.exists(db_path):
        return None

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT MAX(timestamp) FROM inventory_history")
        row = cursor.fetchone()
        result = row[0] if row else None
        return result
    except Exception:
        return None
    finally:
        conn.close()

# occlusion_history table operation
def add_occlusion_record(shelf_id, timestamp):
    # 若table不存在, 初始化資料庫結構
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS occulsion_history
            (id INTEGER PRIMARY KEY AUTOINCREMENT,
            shelf_id INTEGER,
            timestamp TEXT)
        '''
    )
    conn.commit()
    # 新增紀錄
    cursor.execute(
        '''
        INSERT INTO occulsion_history
            (shelf_id, timestamp)
        VALUES (?, ?)
        ''',
        (
            shelf_id,
            timestamp
        )
    )
    conn.commit()
    conn.close()

def check_recent_occlusion(shelf_id, minutes=10):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    if not os.path.exists(db_path):
        return False

    # 計算要尋找的起始時間
    ts_start = (datetime.datetime.now() - datetime.timedelta(minutes=minutes)).strftime("%Y%m%d_%H%M%S")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            '''
            SELECT COUNT(*)
            FROM occulsion_history
            WHERE shelf_id = ?
              AND timestamp >= ?
            ''',
            (shelf_id, ts_start)
        )
        row = cursor.fetchone()
        # 回傳是否找到遮蔽紀錄
        return row[0] > 0 if row else False
    except Exception:
        return False
    finally:
        conn.close()

# brm_history table operation
def add_brm_records(shelf_id, timestamp, zone_name, inventory_info):
    # 若table不存在, 初始化資料庫結構
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS brm_history
            (id INTEGER PRIMARY KEY AUTOINCREMENT,
            shelf_id INTEGER,
            timestamp TEXT,
            zone_name TEXT,
            inventory_info TEXT)
        '''
    )
    # 新增紀錄
    cursor.execute(
        '''
        INSERT INTO brm_history
            (shelf_id, timestamp, zone_name, inventory_info)
        VALUES (?, ?, ?, ?)
        ''',
        (shelf_id, timestamp, zone_name, inventory_info)
    )
    conn.commit()
    conn.close()

def get_recent_latest_brm_records(shelf_id, timestamp, zone_name, seconds):
    db_path = os.path.join(config.HISTORY_DIR, str(shelf_id), config.SEHLF_DB_FILE)
    if not os.path.exists(db_path):
        return None

    # 計算要尋找的時間範圍
    try:
        ts_ref = datetime.datetime.strptime(timestamp, "%Y%m%d_%H%M%S")
        ts_start = (ts_ref - datetime.timedelta(seconds=seconds)).strftime("%Y%m%d_%H%M%S")
    except Exception:
        return None

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            '''
            SELECT timestamp, inventory_info
            FROM brm_history
            WHERE shelf_id = ?
            AND zone_name = ?
            AND timestamp <= ?
            AND timestamp >= ?
            ORDER BY timestamp DESC
            LIMIT 1
            ''',
            (shelf_id, zone_name, timestamp, ts_start)
        )
        return cursor.fetchone()
    except Exception:
        return None
    finally:
        conn.close()

# system_settings table operation
def get_setting(key, default):
    conn = sqlite3.connect(config.SETTING_DB_PATH)
    try:
        res = pd.read_sql(f"SELECT value FROM system_settings WHERE key='{key}'", conn)
        return int(res.iloc[0]['value']) if not res.empty else default
    except Exception:
        return default
    finally:
        conn.close()

def save_setting(key, value):
    conn = sqlite3.connect(config.SETTING_DB_PATH)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS system_settings (key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("REPLACE INTO system_settings (key, value) VALUES (?, ?)", (key, str(value)))
        conn.commit();
    except Exception:
        pass
    finally:
        conn.close()


# enhanced_inventory table operation
def get_store_stock_by_product_id(product_id):
    if not os.path.exists(config.INVENTORY_DB_PATH):
        return None

    conn = sqlite3.connect(config.INVENTORY_DB_PATH)
    cursor = conn.cursor()
    try:
        # 查詢資料
        product_id = str(product_id)
        cursor.execute(
            """
            SELECT store_stock
            FROM enhanced_inventory
            WHERE product_id = ?
            """, (product_id,)
        )
        result = cursor.fetchone()
    except Exception:
        result = None
    conn.close()

    if result is not None:
        return result[0]
    else:
        return None
