import streamlit as st
import os
import math
import config
from modules.language import lang
from modules import database as db
from modules import product_list_tool as pltool

def get_alert_summary(current_df, shelf_id=None, timestamp=None, brm_duration=0):
    summary = {"oos": [], "los": [], "brm": []}
    brm_seen_names = set()

    if current_df.empty:
        return summary

    for _, row in current_df.iterrows():
        occ_rate = row['occ_rate']
        zone_name = row['zone_name']
        display_name = pltool.get_product_name_by_zone_name(zone_name)
        restock_qty = int(row['zone_qty'] - row['est_stock_qty'])

        inv_qty = row.get('inventory_qty')
        if inv_qty is None or (isinstance(inv_qty, float) and math.isnan(inv_qty)):
            inventory_qty = "N/A"
        else:
            inventory_qty = int(inv_qty)

        item = {
            "zone_name": zone_name,
            "display_name": display_name,
            "restock_qty": restock_qty,
            "inventory_qty": inventory_qty
        }

        # 判斷 OoS 與 LoS
        if occ_rate < config.OOS_THRESHOLD:
            summary["oos"].append(item)
        elif occ_rate < config.LOS_THRESHOLD:
            summary["los"].append(item)

        # 判斷 BRM
        zone_name = row['zone_name']
        if shelf_id:
            # 取得該商品在 timestamp 前幾秒內最新的 BRM 紀錄
            record = db.get_recent_latest_brm_records(shelf_id, timestamp, zone_name, brm_duration)
            if record and zone_name not in brm_seen_names:
                brm_seen_names.add(zone_name)
                item["brm_timestamp"] = record[0]
                item["inventory_info"] = record[1]
                summary["brm"].append(item)

    return summary

def render_planogram(shelf_id):
    st.markdown(f'<div class="shelf-label">📍 {lang("planogram")}</div>', unsafe_allow_html=True)
    img_p = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.INIT_IMG}")
    if os.path.exists(img_p):
        st.image(img_p, use_container_width=True)
    else:
        st.warning(lang("image_not_found"))

def render_live_image(selected_ts, shelf_id):
    # 根據相機狀態決定標籤樣式
    status = db.get_camera_status_by_shelf_id(shelf_id)
    if status == "offline" or status == "tilted":
        status_label = lang('offline') if status == 'offline' else lang('tilted')
        st.markdown(f'<div class="shelf-label-blackbg">🔍 {lang("live_image")} ({status_label})</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="shelf-label">🔍 {lang("live_image")}</div>', unsafe_allow_html=True)
    img_s = os.path.join(config.HISTORY_DIR, str(shelf_id), f"{selected_ts}_ui.jpg")
    if os.path.exists(img_s):
        st.image(img_s, use_container_width=True)
    else:
        st.warning(lang("image_not_found"))

def render_alerts(selected_ts, current_df, aisle_node, shelf_id):
    if not current_df.empty:
        # 只要設定秒數內有 BRM 紀錄就加入 summary["brm"]，這是為了讓 BRM 通知可以在UI上持續顯示設定的秒數
        summary = get_alert_summary(current_df, shelf_id, selected_ts, config.BRM_ALERT_DURATION)
        st.markdown(f"#### 🚨 {lang('stock_alert')}")

        # 🔴 OoS
        if summary["oos"]:
            st.markdown(f"<p style='margin-bottom:2px; font-weight:bold; font-size:1.35em'>🔴 {lang('out_of_stock')} — {len(summary['oos'])} {lang('notices')}</p>", unsafe_allow_html=True)
            for item in summary["oos"]:
                st.markdown(f"""
                    <div class='oos-box'>
                        <div>🔴 {item['display_name']} ({lang('aisle')} {aisle_node}/{lang('shelf')} {shelf_id})</div>
                        <div>📥 {lang('recommended_restock_qty')}: {item['restock_qty']}</div>
                        <div>📦 {lang('inventory_qty')}: {item['inventory_qty']}</div>
                    </div>
                """, unsafe_allow_html=True)

        # 🟡 LoS
        if summary["los"]:
            st.markdown(f"<p style='margin-top:6px; margin-bottom:2px; font-weight:bold; font-size:1.35em'>🟡 {lang('low_of_stock')} — {len(summary['los'])} {lang('notices')}</p>", unsafe_allow_html=True)
            for item in summary["los"]:
                st.markdown(f"""
                    <div class='los-box'>
                        <div>🟡 {item['display_name']} ({lang('aisle')} {aisle_node}/{lang('shelf')} {shelf_id})</div>
                        <div>📥 {lang('recommended_restock_qty')}: {item['restock_qty']}</div>
                        <div>📦 {lang('inventory_qty')}: {item['inventory_qty']}</div>
                    </div>
                """, unsafe_allow_html=True)

        # 🟣 Back Row Missing
        if summary["brm"]:
            st.markdown(f"<p style='margin-top:6px; margin-bottom:2px; font-weight:bold; font-size:1.35em'>🟣 {lang('back_row_missing')} — {len(summary['brm'])} {lang('notices')}</p>", unsafe_allow_html=True)
            for item in summary["brm"]:
                brm_ts = item.get("brm_timestamp", "")
                # 格式化顯示時間 (YYYYMMDD_HHMMSS -> YYYY/MM/DD HH:MM:SS)
                if '_' in brm_ts and len(brm_ts) == 15:
                    d_part, t_part = brm_ts.split('_')
                    display_time = f"{d_part[:4]}/{d_part[4:6]}/{d_part[6:8]} {t_part[:2]}:{t_part[2:4]}:{t_part[4:6]}"
                else:
                    display_time = brm_ts

                st.markdown(f"""
                    <div class='brm-box'>
                        <div>🟣 {item['display_name']} ({lang('aisle')} {aisle_node}/{lang('shelf')} {shelf_id})</div>
                        <div>🕒 {lang('occured_at')} {display_time}</div>
                        <div>📦 {lang('inventory_qty')}: {item['inventory_info']}</div>
                    </div>
                """, unsafe_allow_html=True)
