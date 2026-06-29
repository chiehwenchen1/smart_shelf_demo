import requests
import json
import config
import streamlit as st
from modules.language import lang
from modules import database as db
from modules import alert_system

# 🌟 請根據您手機「目前的 Wi-Fi IP」修改，並確認埠口為 8510
ANDROID_APP_URL = f"http://{config.APP_IP_ADDR}:8510/notify"


def send_local_notification(aisle_name, oos_items):
    """發送格式化訊息至 Android 自建 App"""
    payload = {
        "aisle": str(aisle_name),
        "message": str(oos_items)
    }
    headers = {'Content-Type': 'application/json'}

    try:
        response = requests.post(ANDROID_APP_URL, data=json.dumps(payload), headers=headers, timeout=2)
        if response.status_code == 200:
            print(f"✅ [區網通知] 已成功推送到手機: {aisle_name}")
            return True
        return False
    except Exception as e:
        print(f"❌ [區網通知] 連線失敗: {e}")
        return False

def handle_specific_notify():
    # 取得所有啟用的相機的貨架列表
    enabled_cameras = db.get_cameras_info_by_enable(True)

    for _, aisle, shelf_id in enabled_cameras:
        # 抓取該貨架的最新資料
        current_df = db.get_shelf_latest_records(shelf_id)
        if current_df.empty:
            continue

        # 使用 session_state 紀錄上次處理的時間戳記、警報區域、相機狀態，key 包含 shelf_id 以區分不同貨架
        state_key_last_processed = f"last_processed_{shelf_id}"
        if state_key_last_processed not in st.session_state:
            st.session_state[state_key_last_processed] = {
                "timestamp": None,
                "oos_zones": set(),
                "los_zones": set(),
                "brm_zones": set(),
                "camera_status": "online"
            }

        current_timestamp = current_df['timestamp'].iloc[0]
        current_camera_status = db.get_camera_status_by_shelf_id(shelf_id)

        # 只有當時間戳記與上次不同或相機狀態改變時才處理通知
        if st.session_state[state_key_last_processed]["timestamp"] == current_timestamp and \
           st.session_state[state_key_last_processed]["camera_status"] == current_camera_status:
            continue

        try:
            # 分析警報摘要，只要設定秒數內有 BRM 紀錄就加入 summary["brm"]，這是為了讓 BRM 通知可以持續顯示設定的秒數
            summary = alert_system.get_alert_summary(current_df, shelf_id, current_timestamp, config.BRM_ALERT_DURATION)
            current_oos_zones = {item['zone_name'] for item in summary["oos"]}
            current_los_zones = {item['zone_name'] for item in summary["los"]}
            current_brm_zones = {item['zone_name'] for item in summary["brm"]}

            # 取得上次的 LoS 與 OoS 區域
            prev_oos_zones = st.session_state[state_key_last_processed]["oos_zones"]
            prev_los_zones = st.session_state[state_key_last_processed]["los_zones"]
            prev_brm_zones = st.session_state[state_key_last_processed]["brm_zones"]

            # 檢查相機是否從 online -> offline
            prev_camera_status = st.session_state[state_key_last_processed]["camera_status"]
            camera_status_changed_to_offline = prev_camera_status == "online" and current_camera_status == "offline"

            # 檢查通知條件：OoS、LoS、BRM的警報區域有變化，或相機狀態有變化
            should_notify = (current_oos_zones != prev_oos_zones) or \
                            (current_los_zones != prev_los_zones) or \
                            (current_brm_zones != prev_brm_zones) or \
                            (current_camera_status != prev_camera_status)

            # 更新最後處理的時間戳記、警報區域、相機狀態
            st.session_state[state_key_last_processed]["timestamp"] = current_timestamp
            st.session_state[state_key_last_processed]["oos_zones"] = current_oos_zones
            st.session_state[state_key_last_processed]["los_zones"] = current_los_zones
            st.session_state[state_key_last_processed]["brm_zones"] = current_brm_zones
            st.session_state[state_key_last_processed]["camera_status"] = current_camera_status

            if not should_notify:
                continue

            # 組合通知訊息
            notify_items = []
            if current_camera_status == "offline":
                notify_items.append(f"⚫ {lang('offline')}")
            elif current_camera_status == "tilted":
                notify_items.append(f"⚫ {lang('tilted')}")

            for item in summary["oos"]:
                notify_items.append(f"🔴 {lang('out_of_stock')}: {item['display_name']} ({lang('recommended_restock_qty')}: {item['restock_qty']} / {lang('inventory_qty')}: {item['inventory_qty']})")

            for item in summary["los"]:
                notify_items.append(f"🟡 {lang('low_of_stock')}: {item['display_name']} ({lang('recommended_restock_qty')}: {item['restock_qty']} / {lang('inventory_qty')}: {item['inventory_qty']})")

            for item in summary["brm"]:
                notify_items.append(f"🟣 {lang('back_row_missing')}: {item['display_name']} ({lang('inventory_qty')}: {item['inventory_info']})")

            items_str = "\n".join(notify_items)
            send_local_notification(f"{lang('aisle')} {aisle}/{lang('shelf')} {shelf_id}", items_str)

        except Exception as e:
            print(f"解析貨架 {shelf_id} 資料失敗: {e}")