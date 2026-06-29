import streamlit as st
import streamlit.components.v1 as components
from modules.language import lang
from modules import database as db
import config
import time
import os
import glob

def render_refresh_ui():
    if "auto_refresh_enabled" not in st.session_state:
        st.session_state["auto_refresh_enabled"] = db.get_setting("auto_refresh_enabled", 1) == 1
    if "refresh_interval_sec" not in st.session_state:
        st.session_state["refresh_interval_sec"] = db.get_setting("refresh_interval_sec", config.DEFAULT_REFRESH_INTERVAL)

    with st.expander(f"🔄 {lang('auto_refresh')}", expanded=True):
        st.checkbox(f"{lang('enabled')}", key="auto_refresh_enabled")
        st.number_input(f"{lang('refresh_interval_sec')}", min_value=5, key="refresh_interval_sec")

        if st.button(f"💾 {lang('save_settings')}"):
            db.save_setting("refresh_interval_sec", st.session_state["refresh_interval_sec"])
            db.save_setting("auto_refresh_enabled", 1 if st.session_state["auto_refresh_enabled"] else 0)
            st.rerun()

        # 建立按鈕觸發 Streamlit soft rerun，並在 Java Script 隱藏它
        st.button(f"{lang('update_data')}", key="soft_refresh_trigger")

        st.markdown(f"""
            <div style="background:#222;color:#0f0;padding:5px;text-align:center;font-family:monospace;border-radius:5px;" 
                 id="timer_display"
                 data-active="{"true" if st.session_state["auto_refresh_enabled"] else "false"}"
                 data-interval="{st.session_state["refresh_interval_sec"]}">
                {"Enabled" if st.session_state["auto_refresh_enabled"] else "Disabled"} | NEXT: {st.session_state["refresh_interval_sec"]}s
            </div>
        """, unsafe_allow_html=True)
    '''
    with st.expander("🛠️ 資料庫控制", expanded=False):
        if st.button("💣 重置"):
            reset_all_records(shelf_id)
            st.warning("資料庫已重置!"); st.rerun()
    '''

def run_js_refresh():
    js_code = f"""
        <script>
            var dummy={time.time()}  // 透過動態時間戳記強制重新載入這段script
            var count = -1;

            function timer(){{
                var box=window.parent.document.getElementById('timer_display');
                if(!box) {{ setTimeout(timer, 1000); return; }}

                var active = box.getAttribute('data-active') === 'true';
                var interval = parseInt(box.getAttribute('data-interval'));

                if (count < 0 || count > interval) count = interval;

                // 每次都尋找按鈕並隱藏，確保 fragment 更新後按鈕仍能被隱藏
                var refreshBtn = null;
                var btns = window.parent.document.querySelectorAll('button');
                for (var i = 0; i < btns.length; i++) {{
                    if (btns[i].innerText.includes("{lang('update_data')}")) {{
                        refreshBtn = btns[i];
                        refreshBtn.parentElement.parentElement.style.display = 'none';
                        break;
                    }}
                }}

                if(!active){{
                    box.innerHTML='Disabled | NEXT: —';
                    count = interval;
                    setTimeout(timer, 1000);
                    return;
                }}
                if(count<=0){{
                    box.innerHTML='Enabled | Reloading...';
                    if(refreshBtn) refreshBtn.click();
                    // 重設計時器並繼續倒數迴圈
                    count = interval;
                    setTimeout(timer, 1000);
                }}
                else{{
                    box.innerHTML='Enabled | NEXT: '+count+'s';
                    count--;
                    setTimeout(timer,1000);
                }}
            }}
            timer();
        </script>
    """
    components.html(js_code, height=0)

def reset_all_records(shelf_id):
    db.clear_shelf_records(shelf_id)

    extensions = ["*.jpg", "*.json"]
    for ext in extensions:
        files = glob.glob(os.path.join(config.HISTORY_DIR, str(shelf_id), ext))
        for f in files:
            try:
                os.remove(f)
            except:
                pass
