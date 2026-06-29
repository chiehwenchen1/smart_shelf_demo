import config

TRANSLATIONS = {
    "en": {
        # ui.py
        "page_title": "USI Smart Retail OS",
        "no_shelf_data": "No shelf data available.",
        "control_center_title": "Control Center",
        "main_title": "USI Smart Retail OS - Smart Shelf",
        # shelf_manager.py
        "store_management": "Store Management",
        "shelf_selection": "Shelf Selection",
        "store": "Store",
        "aisle": "Aisle",
        "shelf": "Shelf",
        "time_selection": "Time Selection",
        "select_date": "Select Date",
        "select_time": "Select Time",
        "only_one_record": "Only one record",
        "layer_control": "Layer Control",
        "stock_alert": "Stock Alert",
        "phone_notification": "Phone notification (Local Network)",
        "product_analysis": "Product Analysis",
        "shelf_database": "Shelf Database",
        # refresh_tool.py
        "auto_refresh": "Auto Refresh",
        "enabled": "Enabled",
        "refresh_interval_sec": "Refresh Interval (Second)",
        "save_settings": "Save Settings",
        "update_data": "Update Data",
        # alert_system.py
        "planogram": "Planogram",
        "live_image": "Live Image",
        "offline": "Offline",
        "tilted": "Tilted",
        "image_not_found": "Image not found",
        "out_of_stock": "Out of Stock",
        "low_of_stock": "Low of Stock",
        "back_row_missing": "Back Row Missing",
        "notices": "notices",
        "recommended_restock_qty": "Recommended restock quantity",
        "occured_at": "Occured at",
        "inventory_qty": "Inventory quantity",
        # analytics.py
        "select_product": "Select Product",
        "estimated_stock_qty": "Estimated stock quantity",
        # store_multi_shelf.py
        "no_shelf_data_yet": "No shelf data yet",
        "no_shelf": "No Shelf",
        "cannot_load_image": "Cannot load image",
    },
    "ch": {
        # ui.py
        "page_title": "USI Smart Retail OS",
        "no_shelf_data": "尚無貨架資料",
        "control_center_title": "控制中心",
        "main_title": "USI Smart Retail OS - Smart Shelf",
        # shelf_manager.py
        "store_management": "門市管理",
        "shelf_selection": "貨架選擇",
        "store": "門市",
        "aisle": "走道",
        "shelf": "貨架",
        "time_selection": "時間選擇",
        "select_date": "選擇日期",
        "select_time": "選擇時間",
        "only_one_record": "僅有一筆紀錄",
        "layer_control": "顯示控制",
        "stock_alert": "庫存警報",
        "phone_notification": "手機通知 (區域網路)",
        "product_analysis": "商品分析",
        "shelf_database": "貨架資料庫",
        # refresh_tool.py
        "auto_refresh": "自動更新",
        "enabled": "啟動",
        "refresh_interval_sec": "更新間隔秒數",
        "save_settings": "儲存設定",
        "update_data": "更新資料",
        # alert_system.py
        "planogram": "陳列圖",
        "live_image": "實際圖",
        "offline": "離線",
        "tilted": "傾斜",
        "image_not_found": "找不到影像",
        "out_of_stock": "缺貨",
        "low_of_stock": "低庫存",
        "back_row_missing": "後排缺貨",
        "notices": "項通知",
        "recommended_restock_qty": "建議補貨量",
        "occured_at": "發生於",
        "inventory_qty": "庫存量",
        # analytics.py
        "select_product": "選擇商品",
        "estimated_stock_qty": "預估架上數量",
        # store_multi_shelf.py
        "no_shelf_data_yet": "尚無貨架影像資料",
        "no_shelf": "無貨架",
        "cannot_load_image": "無法載入影像",
    }
}

# 取得目前設定的語言字典
language = TRANSLATIONS.get(config.LANGUAGE, TRANSLATIONS["en"])

def lang(key):
    return language.get(key, key)
