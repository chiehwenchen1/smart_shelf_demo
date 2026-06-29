import streamlit as st
import plotly.express as px
from modules.language import lang
from modules import product_list_tool as pltool

def render_item_trend(history_df):
    st.divider()
    t_col1, t_col2 = st.columns([7, 3])
    with t_col1: st.markdown(f"### 🔍 {lang('product_analysis')}")
    with t_col2:
        # 建立 zone_id -> ch_name 的對照表
        zone_df = history_df[['zone_id', 'zone_name']].drop_duplicates()
        id_to_ch_name = {
            row.zone_id: pltool.get_product_name_by_zone_name(row.zone_name)
            for _, row in zone_df.iterrows()
        }
        id_to_name = (
            history_df[['zone_id', 'zone_name']]
            .drop_duplicates()
            .set_index('zone_id')['zone_name']
            .to_dict()
        )
        item_id = st.selectbox(
            f"🎯 {lang('select_product')}",
            options=sorted(id_to_ch_name.keys()),
            format_func=lambda x: f"{x}. {id_to_ch_name[x]}"
        )
    item_df = history_df[history_df['zone_id'] == item_id]
    fig = px.line(item_df, x='display_time', y='est_stock_qty', title=f"【{id_to_ch_name[item_id]}】{lang('estimated_stock_qty')}", markers=True)
    fig.update_yaxes()
    st.plotly_chart(fig, use_container_width=True)