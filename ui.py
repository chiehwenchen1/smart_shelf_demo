import streamlit as st
from modules.language import lang
from modules import database as db
from modules import notification_v2
from modules import alert_system, analytics, shelf_manager, refresh_tool, store_multi_shelf

# 樣式設定
st.set_page_config(page_title=lang("page_title"), layout="wide", initial_sidebar_state="collapsed")

# ===== 彈出視窗模式：?popup=analytics 或 ?popup=database =====
_popup = st.query_params.get("popup", "")
_shelf_id = st.query_params.get("shelf_id", "")
if _popup and _shelf_id:
    if _popup == "analytics":
        st.markdown(f"""
            <style>
            .block-container {{ padding: 1rem 2rem !important; background-color: #f4f7f9; }}
            header, footer {{ visibility: hidden; height: 0; }}
            .hawk-header {{ background-color: #ffffff; border-bottom: 1px solid #ddd; padding: 10px 20px; margin-bottom: 10px; }}
            .hawk-title {{ color: #3366cc; font-size: 22px; font-weight: bold; }}
            </style>
            <div class="hawk-header"><span class="hawk-title">🔍 {lang("product_analysis")}</span></div>
            """, unsafe_allow_html=True)
        history_df = db.get_shelf_records(_shelf_id)
        if not history_df.empty:
            analytics.render_item_trend(history_df)
        else:
            st.info(lang("no_shelf_data"))
        st.stop()  # 不再往下執行主畫面

    elif _popup == "database":
        st.markdown(f"""
            <style>
            .block-container {{ padding: 1rem 2rem !important; background-color: #f4f7f9; }}
            header, footer {{ visibility: hidden; height: 0; }}
            .hawk-header {{ background-color: #ffffff; border-bottom: 1px solid #ddd; padding: 10px 20px; margin-bottom: 10px; }}
            .hawk-title {{ color: #3366cc; font-size: 22px; font-weight: bold; }}
            </style>
            <div class="hawk-header"><span class="hawk-title">📋 {lang("shelf_database")}</span></div>
            """, unsafe_allow_html=True)
        current_df = db.get_shelf_latest_records(_shelf_id)
        if not current_df.empty:
            st.dataframe(
                current_df[['zone_id', 'zone_name', 'product_id', 'zone_qty', 'est_stock_qty', 'inventory_qty']],
                use_container_width=True,
                height=600
            )
        else:
            st.info(lang("no_shelf_data"))
        st.stop()

# ===== 處理從九宮格圖片點擊而來的導覽需求 =====
_sel_aisle = st.query_params.get("select_aisle")
_sel_shelf = st.query_params.get("select_shelf")
if _sel_aisle and _sel_shelf:
    st.session_state["is_store_management_mode"] = False
    st.session_state["store_selected_store"] = "NK1 Optical-Lab"
    st.session_state["store_selected_aisle"] = int(_sel_aisle)
    st.session_state["store_selected_shelf"] = int(_sel_shelf)
    st.query_params.clear()

# ===== 主畫面通用樣式 =====
st.markdown(f"""
    <style>
    .block-container {{ padding: 0.5rem 1rem !important; background-color: #f4f7f9; }}
    header, footer {{ visibility: hidden; height: 0; }}
    .hawk-header {{ background-color: #ffffff; border-bottom: 1px solid #ddd; padding: 10px 20px; display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
    .hawk-title {{ color: #3366cc; font-size: 22px; font-weight: bold; }}
    .shelf-label {{ background-color: #3366cc; color: white; padding: 4px 12px; border-radius: 4px 4px 0 0; font-size: 13px; font-weight: bold; text-align: center; }}
    .shelf-label-blackbg {{ background-color: black; color: white; padding: 4px 12px; border-radius: 4px 4px 0 0; font-size: 13px; font-weight: bold; text-align: center; }}
    .oos-box {{ border: 2px solid #FF4B4B; color: #FF4B4B; padding: 8px; border-radius: 5px; margin-bottom: 5px; font-weight: bold; font-size: 1.1em; background: #fff5f5; }}
    .los-box {{ border: 2px solid #FFD700; color: #B8860B; padding: 8px; border-radius: 5px; margin-bottom: 5px; font-weight: bold; font-size: 1.1em; background: #fffdf0; }}
    .brm-box {{ border: 2px solid #9C27B0; color: #9C27B0; padding: 8px; border-radius: 5px; margin-bottom: 5px; font-weight: bold; font-size: 1.1em; background: #f3e5f5; }}
    </style>
    """, unsafe_allow_html=True)

st.markdown(f'<div class="hawk-header"><div class="hawk-title">🖥️ {lang("control_center_title")}</div></div>', unsafe_allow_html=True)
# 使用 fragment 包裹需要自動更新的區塊
@st.fragment
def render_main_content():
    ctrl_left, main_right = st.columns([2.2, 7.8])

    with ctrl_left:
        st.markdown(f"#### {lang('main_title')}")
        current_df, selected_ts, aisle_node, shelf_id, layers = shelf_manager.render_sidebar()
        refresh_tool.render_refresh_ui()

    with main_right:
        is_store_mgmt = st.session_state.get("is_store_management_mode", False)
        if is_store_mgmt or (selected_ts is None and not layers):
            store_multi_shelf.render_multi_shelf_grid()
        elif selected_ts and layers:
            show_total = layers.get('show_total', True)
            if show_total:
                plan_col, actual_col, alert_col = st.columns([3.5, 3.5, 3.0])
                with plan_col:
                    alert_system.render_planogram(shelf_id)
                with actual_col:
                    alert_system.render_live_image(selected_ts, shelf_id)
                with alert_col:
                    alert_system.render_alerts(selected_ts, current_df, aisle_node, shelf_id)
            else:
                plan_col, actual_col = st.columns(2)
                with plan_col:
                    alert_system.render_planogram(shelf_id)
                with actual_col:
                    alert_system.render_live_image(selected_ts, shelf_id)

            if layers.get("show_notify_2", False):
                notification_v2.handle_specific_notify()

refresh_tool.run_js_refresh()
render_main_content()