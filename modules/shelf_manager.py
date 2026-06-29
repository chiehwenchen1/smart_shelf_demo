import streamlit as st
from datetime import datetime, timedelta
import pandas as pd
from modules.language import lang
from modules import database as db
from modules import store_multi_shelf

def on_store_change():
    # 當商店下拉選單改變時呼叫
    if st.session_state["store_selector"] == f"🏪 {lang('store_management')}":
        st.session_state["is_store_management_mode"] = True
    else:
        st.session_state["is_store_management_mode"] = False

def render_sidebar():
    current_df = pd.DataFrame()
    with st.expander(f"🏬 {lang('shelf_selection')}", expanded=True):
        # 門市管理整合在 shelf 選取中
        if "store_selected_store" in st.session_state:
            st.session_state["store_selector"] = st.session_state["store_selected_store"]
            del st.session_state["store_selected_store"]
        store_options = ["NK1 Optical-Lab", f"🏪 {lang('store_management')}"]
        selected_store = st.selectbox(
            f"{lang('store')}",
            store_options,
            key="store_selector",
            on_change=on_store_change
        )

        # 若選擇門市管理，顯示門市管理介面
        if selected_store == f"🏪 {lang('store_management')}":
            # 回傳空值讓主畫面顯示門市管理
            return None, None, None, None, {}
        else:
            # 不是門市管理模式，清除標記
            st.session_state["is_store_management_mode"] = False

        aisles = db.get_aisle_list()
        default_aisle = st.session_state.get("store_selected_aisle", aisles[0] if aisles else None)
        aisle_node = st.selectbox(
            f"{lang('aisle')}",
            aisles,
            index=aisles.index(default_aisle) if default_aisle in aisles else 0
        )
        shelfs = db.get_shelf_ids_by_aisle(aisle_node)
        default_shelf = st.session_state.get("store_selected_shelf", shelfs[0] if shelfs else None)
        shelf_id = st.selectbox(
            f"{lang('shelf')}",
            shelfs,
            index=shelfs.index(default_shelf) if default_shelf in shelfs else 0
        )

    selected_ts = None
    timestamps = db.get_shelf_timestamps(shelf_id)

    # Parse available dates from timestamps (format: YYYYMMDD_HHMMSS or similar)
    available_dates = sorted(set(
        ts.split('_')[0] if '_' in ts else ts[:8]
        for ts in timestamps
    ))

    with st.expander(f"🕒 {lang('time_selection')}", expanded=True):

        # Date selection
        if len(available_dates) > 0:
            # Convert to display format YYYY-MM-DD
            available_dates_display = [
                f"{d[:4]}-{d[4:6]}-{d[6:8]}"
                for d in available_dates
            ]

            col1, col2, col3 = st.columns([1.3, 1, 1])
            with col1:
                # Find current index
                current_date_idx = len(available_dates) - 1
                selected_date_display = st.selectbox(
                    f"{lang('select_date')}",
                    options=available_dates_display,
                    index=current_date_idx
                )
                selected_date_raw = available_dates[available_dates_display.index(selected_date_display)]
            with col2:
                # Previous day (gray/disclaimer)
                prev_date = datetime.strptime(selected_date_raw, "%Y%m%d") - timedelta(days=1)
                prev_date_str = prev_date.strftime("%Y-%m-%d")
                st.markdown(f"<span style='color:#999'>⬅ {prev_date_str}</span>", unsafe_allow_html=True)
            with col3:
                # Next day (gray/disclaimer)
                next_date = datetime.strptime(selected_date_raw, "%Y%m%d") + timedelta(days=1)
                next_date_str = next_date.strftime("%Y-%m-%d")
                st.markdown(f"<span style='color:#999'>{next_date_str} ➡</span>", unsafe_allow_html=True)

            # Filter timestamps by selected date
            filtered_ts = [ts for ts in timestamps if ts.startswith(selected_date_raw)]
        else:
            filtered_ts = timestamps

        # Time slider for selected date
        if filtered_ts:
            ts_map = {
                ts.split('_')[1][:2] + ":" +
                ts.split('_')[1][2:4] + ":" +
                ts.split('_')[1][4:6]: ts
                for ts in filtered_ts
                if "_" in ts
            }
            display_ts = list(ts_map.keys())[::-1]
            if display_ts:
                if len(display_ts) > 1:
                    selected_display_ts = st.select_slider(
                        f"{lang('select_time')}",
                        options=display_ts,
                        value=display_ts[-1]
                    )
                else:
                    # 當只有一筆資料時，直接選取並顯示提示
                    selected_display_ts = display_ts[0]
                    st.info(f"{lang('only_one_record')}: {selected_display_ts}")

                selected_ts = ts_map[selected_display_ts]
                current_df = db.get_shelf_records_by_timestamp(shelf_id, selected_ts)

    with st.expander(f"⚙️ {lang('layer_control')}", expanded=True):
        layers = {
            "show_total": st.checkbox(f"{lang('stock_alert')}", value=True),
            "show_notify_2": st.checkbox(f"{lang('phone_notification')}", value=True)
        }
        # 商品分析 / 貨架資料庫 - 點按鈕開新視窗
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if st.button(f"🔍 {lang('product_analysis')}", use_container_width=True, key="btn_analytics"):
                _open_popup("analytics", shelf_id)
        with col_btn2:
            if st.button(f"📋 {lang('shelf_database')}", use_container_width=True, key="btn_database"):
                _open_popup("database", shelf_id)
    return current_df, selected_ts, aisle_node, shelf_id, layers


def _open_popup(page, shelf_id):
    """使用 JavaScript 開啟新分頁 (Streamlit 無原生多視窗支援)"""
    # 從 location.origin 自動取得主機位置
    st.components.v1.html(
        f"""<script>
            var url = window.parent.location.origin + '/?popup={page}&shelf_id={shelf_id}';
            window.open(url, '_{page}', 'width=1200,height=800');
        </script>""",
        height=0
    )


def render_store_management_inline():
    """在 Shelf Selection 內部顯示門市管理 (僅選擇器)"""
    # 標記門市管理模式
    st.session_state["is_store_management_mode"] = True
    store_multi_shelf.render_store_management_section()
