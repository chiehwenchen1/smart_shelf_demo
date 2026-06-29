import os

def search_file_in_parent_folder(filename):
    dir = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        candidate = os.path.join(dir, filename)
        if os.path.exists(candidate):
            return candidate
        if dir == os.path.dirname(dir):
            return f"./{filename}"
        dir = os.path.dirname(dir)
    return f"./{filename}"

# Language setting
LANGUAGE = "en"                 # "en" for English, "ch" for Chinese

# Shelf monitor setting
PROTOCOL = "HTTP"               # HTTP, RTSP
IP_ADDR = "192.168.40.18"       # camera IP address
SCREEN_ROTATION = "ccw90"       # "none", "cw90", "ccw90"
HTTP_PREVIEW_INTERVAL = 1.0     # preview image refresh interval (second) for HTTP
PREVIEW_WIDTH = 800             # preview image width
PREVIEW_HEIGHT = 450            # preview image height
OOS_THRESHOLD = 0.10            # out of stock threshold
LOS_THRESHOLD = 0.60            # low of stock threshold
DEFAULT_MONITOR_INTERVAL = 5    # default shelf monitor interval (second)
OCCULSION_THRESHOLD = 5         # difference in estimated stock quantity that is considered as shelf occlusion
BACK_ROW_MISSING_THRESHOLD = 3  # difference in reduced inventory quantity and reduced stock quantity that is considered as back row missing
TILT_ANGLE_THRESHOLD = 3        # tilt angle (degree) that is considered as shelf tilt

# Web UI setting
DEFAULT_REFRESH_INTERVAL = 5    # default web UI refresh interval (second)
BRM_ALERT_DURATION = 600        # back row missing alert message display duration (seconds)

# App setting
APP_IP_ADDR = "192.168.40.17"   # IP address of the phone to receive notification

# Input file path
SKU110K_MODEL_PATH = "./model/sku110k.pt"
YOLOV5_REPO_PATH = "./yolov5"
PRODUCT_LIST_CSV_PATH = search_file_in_parent_folder("sku_v3.csv")
INVENTORY_DB_PATH = search_file_in_parent_folder("EDGE_DB.db")

# Result directory
PROFILE_DIR = "profile"
HISTORY_DIR = "history"

# Result file path
SHELF_REGION_JSON = "shelf_region.json"
SHELF_REGION_IMG = "shelf_region.jpg"
ZONE_CONFIG_JSON = "zone_config.json"
ZONE_CONFIG_IMG = "zone_config.jpg"
INIT_IMG = "init.jpg"
INIT_OBJECT_IMG = "init_object.jpg"
INIT_PROFILE_JSON = "init_profile.json"
INIT_PROFILE_IMG = "init_profile.jpg"
SEHLF_DB_FILE = "shelf_history.db"
SETTING_DB_PATH = os.path.join(HISTORY_DIR, "setting.db")
CAMERA_DB_PATH = os.path.join(HISTORY_DIR, "camera.db")
