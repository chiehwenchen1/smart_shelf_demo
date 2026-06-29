"""
Store Multi-Shelf Display Module
貨架多畫面顯示模組 - 以九宮格方式呈現多個貨架即時影像
不影響主架構，透過 sidebar 的 Store Management 區塊呼叫
"""

import streamlit as st
import os
import base64
import config
from modules.language import lang
from modules import database as db

def get_img_as_base64(file_path):
    # 將圖片檔案轉換為base64字串以用於HTML顯示
    if not file_path or not os.path.exists(file_path):
        return None
    try:
        with open(file_path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except:
        return None

def render_multi_shelf_grid():
    # 在主頁面顯示九宮格貨架影像
    shelf_data = []
    aisles = db.get_aisle_list()
    for aisle in aisles:
        shelf_ids = db.get_shelf_ids_by_aisle(aisle)
        for shelf_id in shelf_ids:
            # 取得最新一筆完整紀錄
            latest_df = db.get_shelf_latest_records(shelf_id)
            # 檢查相機連線狀態
            status = db.get_camera_status_by_shelf_id(shelf_id)

            # 如果有歷史資料就加入顯示列表
            if not latest_df.empty:
                if status == "offline" or status == "tilted":
                    shelf_data.append({
                        "aisle": aisle,
                        "shelf_id": shelf_id,
                        "timestamp": None,
                        "has_oos": False,
                        "has_los": False,
                        "has_brm": False,
                        "status": status
                    })
                elif status == "online":
                    timestamp = latest_df['timestamp'].iloc[0]
                    # 檢查是否有任一區域缺貨 (OoS) 或 低庫存 (LoS)
                    has_oos = (latest_df['occ_rate'] < config.OOS_THRESHOLD).any()
                    has_los = (
                        (latest_df['occ_rate'] < config.LOS_THRESHOLD) &
                        (latest_df['occ_rate'] >= config.OOS_THRESHOLD)).any()
                    # 檢查是否有後排缺貨 (BRM)
                    has_brm = False
                    for _, row in latest_df.iterrows():
                        if db.get_recent_latest_brm_records(shelf_id, timestamp, row['zone_name'], 0):
                            has_brm = True
                            break

                    shelf_data.append({
                        "aisle": aisle,
                        "shelf_id": shelf_id,
                        "timestamp": timestamp,
                        "has_oos": has_oos,
                        "has_los": has_los,
                        "has_brm": has_brm,
                        "status": status
                    })

    if len(shelf_data) == 0:
        st.info(f"⚠️ {lang('no_shelf_data_yet')}")
        return

    # 九宮格顯示 (4x3)
    shelf_idx = 0
    for row in range(3):
        cols = st.columns(4)
        for col_idx in range(4):
            if shelf_idx >= len(shelf_data):
                # 空白格子
                with cols[col_idx]:
                    st.markdown(f"""
                        <div style='background:#eef2f7;border:1px dashed #ccc;
                        border-radius:4px;height:200px;display:flex;align-items:center;
                        justify-content:center;color:#999;font-size:24px'>{lang('no_shelf')}</div>""",
                        unsafe_allow_html=True
                    )
            else:
                data = shelf_data[shelf_idx]
                with cols[col_idx]:
                    if data.get("status") == "offline" or data.get("status") == "tilted":
                        # 顯示 Offline 或 Tilted 狀態 (黑色背景，白色字)
                        status_label = lang('offline') if data.get('status') == 'offline' else lang('tilted')
                        st.markdown(f"""
                            <div style='background:black;color:white;padding:3px 8px;
                            border-radius:4px 4px 0 0;font-size:12px;text-align:center;
                            font-weight:bold'>{lang('aisle')} {data['aisle']} - {lang('shelf')} {data['shelf_id']}</div>
                            <div style='background:black;border:1px solid #333;
                            border-radius:0 0 4px 4px;height:400px;display:flex;align-items:center;
                            justify-content:center;color:white;font-size:24px'>{status_label}</div>""",
                            unsafe_allow_html=True
                        )
                    else:
                        img_url = os.path.join(config.HISTORY_DIR, str(data['shelf_id']), f"{data['timestamp']}_ui.jpg")
                        # 貨架標題
                        title = f"{lang('aisle')} {data['aisle']} - {lang('shelf')} {data['shelf_id']}"
                        # 決定標題背景顏色：OoS (紅色) > LoS (黃色) > BRM (紫色) > 正常 (藍色)
                        if data.get("has_oos"):
                            header_bg = "#D32F2F"
                        elif data.get("has_los"):
                            header_bg = "#EE9B00"
                        elif data.get("has_brm"):
                            header_bg = "#9C27B0"
                        else:
                            header_bg = "#3366cc"
                        st.markdown(f"""
                            <div style='background:{header_bg};color:white;padding:3px 8px;
                            border-radius:4px 4px 0 0;font-size:12px;text-align:center;
                            font-weight:bold'>{title}</div>""",
                            unsafe_allow_html=True
                        )
                        # 貨架圖片
                        img_b64 = get_img_as_base64(img_url)
                        if img_b64:
                            # 建立點擊圖片後的跳轉網址（帶有走道與貨架參數）
                            href = f"/?select_aisle={data['aisle']}&select_shelf={data['shelf_id']}"
                            st.markdown(f"""
                                <a href='{href}' target='_self'>
                                <img src='data:image/jpeg;base64,{img_b64}' style='display: block; margin: 0 auto; max-width: 100%; max-height: 400px; border-radius: 0 0 4px 4px; cursor: pointer;'>
                                </a>""",
                                unsafe_allow_html=True
                            )
                        else:
                            st.warning(f"⚠️ {lang('cannot_load_image')}")

            shelf_idx += 1