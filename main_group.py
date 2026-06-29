import config
import cv2
import tkinter as tk
import numpy as np
from PIL import Image, ImageTk
import threading
import time
import datetime
import json
import requests
import math
import os
from modules import database as db
from modules import draw_tool
from modules import missing_detector
from modules import object_detector
from modules import tilt_detector
from modules.auto_sku_roi import SmartShelfAnalyzer


# =========================
# 全域變數
# =========================
model = None
frames = {}           # {mac: frame }
stream_flags = {}     # {mac: {streaming: bool, last_http_fetch_time: float} }

black_color = (0, 0, 0)       # 黑色
blue_color = (255, 0, 0)      # 藍色
green_color = (0, 255, 0)     # 綠色
red_color = (0, 0, 255)       # 紅色
yellow_color = (0, 255, 255)  # 黃色
purple_color = (255, 0, 255)  # 紫色

# Tkinter元件
video_canvas = None
shelf_region_btn = None
zone_btn = None
monitor_btn = None
countdown_label = None
message_label = None

# 相機預覽畫面
is_streaming = True
last_http_fetch_time = 0
preview = {}   # dict: {x,y,w,h}

# 貨架範圍
cur_shelf_region_camera = None   # (x, y, w, h)
current_camera_mac = None

# 商品區域規劃
draw_mode = draw_tool.DRAW_NONE
rectangles = []   # list of dict: {x,y,w,h,label}

# 貨架監控
monitor_thread = None
monitor_event = threading.Event()
is_monitoring = False
monitor_interval_var = None
interval_entry = None


# =========================
# 設定貨架範圍
# =========================
def save_shelf_region_to_json(shelf_id, shelf_region_canvas, shelf_region_camera):
    canvas_x, canvas_y, canvas_w, canvas_h = shelf_region_canvas
    camera_x, camera_y, camera_w, camera_h = shelf_region_camera
    shelf_data = {
        "shelf_region_camera": {
            "x": camera_x,
            "y": camera_y,
            "w": camera_w,
            "h": camera_h
        },
        "shelf_region_canvas": {
            "x": canvas_x,
            "y": canvas_y,
            "w": canvas_w,
            "h": canvas_h
        }
    }
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.SHELF_REGION_JSON}")
    with open(file, "w", encoding="utf-8") as f:
        json.dump(shelf_data, f, indent=4, ensure_ascii=False)

def save_shelf_region_to_img(shelf_id, frame, shelf_region_camera):
    local_frame = frame.copy()

    camera_x, camera_y, camera_w, camera_h = shelf_region_camera
    cv2.rectangle(local_frame, (camera_x, camera_y), (camera_x + camera_w, camera_y + camera_h), blue_color, 1)
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.SHELF_REGION_IMG}")
    cv2.imwrite(file, local_frame)

def load_shelf_region(shelf_id):
    if shelf_id is None:
        return None, None

    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.SHELF_REGION_JSON}")
    if not os.path.exists(file):
        return None, None

    with open(file, "r", encoding="utf-8") as f:
        data = json.load(f)

    camera = data.get("shelf_region_camera")
    canvas = data.get("shelf_region_canvas")

    if camera and canvas:
        shelf_region_camera = (
            camera["x"],
            camera["y"],
            camera["w"],
            camera["h"]
        )
        shelf_region_canvas = (
            canvas["x"],
            canvas["y"],
            canvas["w"],
            canvas["h"]
        )
    return shelf_region_camera, shelf_region_canvas

def cancel_set_shelf_region(event=None):
    global stream_flags, current_camera_mac, draw_mode

    if draw_mode != draw_tool.DRAW_SHELF:
        return

    # 取消綁定滑鼠鍵盤事件
    draw_tool.deinit_draw_tool(video_canvas)
    window.unbind("<Escape>")

    # 清除shelf region的框
    video_canvas.delete("grid")

    # 重啟streaming
    stream_flags[current_camera_mac]["streaming"] = True
    update_preview_frame(window)

    draw_mode = draw_tool.DRAW_NONE

    shelf_region_btn.config(
        text="Set Shelf Region",
        bg="#FF5722"
    )

    if event:  # Cancel by Esc
        message_label.config(text=f"Set shelf region is canceled")

def set_shelf_region(camera_mac, shelf_id):
    global frames, stream_flags, current_camera_mac, draw_mode, rectangles
    global cur_shelf_region_camera, preview

    if not camera_mac or not shelf_id:
        return

    current_frame = frames.get(camera_mac)
    if current_frame is None:
        return

    current_camera_mac = camera_mac   # 當按Esc取消時無法取得camera_mac, 因此需紀錄給cancel_set_shelf_region函數使用

    if draw_mode != draw_tool.DRAW_SHELF:  # Start setting shelf region
        stream_flags[camera_mac]["streaming"] = False
        draw_mode = draw_tool.DRAW_SHELF
        rectangles = []

        # 綁定滑鼠鍵盤事件
        shared_state = {
            "rectangles": rectangles,
            "draw_mode": draw_mode,
            "preview": preview,
            "shelf_region_canvas": None
        }
        draw_tool.init_draw_tool(video_canvas, shared_state, None, None)
        window.bind("<Escape>", cancel_set_shelf_region)

        shelf_region_btn.config(
            text="Finish",
            bg="#4CAF50"
        )

        message_label.config(
            text="Set shelf region\n"
                 "- Left-drag to draw shelf region\n"
                 "- Press Esc to cancel"
        )
    else:  # Finish setting shelf region
        if len(rectangles) > 0:
            rect = rectangles[0]
            shelf_region_canvas = (rect["x"], rect["y"], rect["w"], rect["h"])
            cam_h, cam_w = current_frame.shape[:2]
            # 存在 cur_shelf_region_camera 給 update_preview_frame 畫框
            cur_shelf_region_camera = canvas_to_camera_coordinate(shelf_region_canvas, cam_w, cam_h, preview)
            save_shelf_region_to_json(shelf_id, shelf_region_canvas, cur_shelf_region_camera)
            save_shelf_region_to_img(shelf_id, current_frame, cur_shelf_region_camera)
            cancel_set_shelf_region()
            message_label.config(text=f"Shelf {shelf_id} region is saved")

# =========================
# 設定商品區域
# =========================
def crop_frame_by_region(frame, region):
    crop_frame = frame.copy()
    if region is not None:
        x, y, w, h = region
        frame_h, frame_w = frame.shape[:2]
        x1 = max(0, x)
        y1 = max(0, y)
        x2 = min(frame_w, x + w)
        y2 = min(frame_h, y + h)
        if x2 > x1 and y2 > y1:
            crop_frame = frame[y1:y2, x1:x2].copy()

    return crop_frame

def canvas_to_camera_coordinate(region, cam_w, cam_h, preview):
    cx, cy, cw, ch = region

    scale_x = cam_w / preview["w"]
    scale_y = cam_h / preview["h"]

    x1 = round((cx - preview["x"]) * scale_x)
    y1 = round((cy - preview["y"]) * scale_y)
    # 計算右下角座標後再相減會比直接縮放寬高更精確
    x2 = round((cx + cw - preview["x"]) * scale_x)
    y2 = round((cy + ch - preview["y"]) * scale_y)
    w, h = x2 - x1, y2 - y1

    return x1, y1, w, h

def camera_to_canvas_coordinate(region, cam_w, cam_h, preview):
    x, y, w, h = region

    scale_x = preview["w"] / cam_w
    scale_y = preview["h"] / cam_h

    cx1 = round(x * scale_x + preview["x"])
    cy1 = round(y * scale_y + preview["y"])
    # 計算右下角座標後再相減會比直接縮放寬高更精確
    cx2 = round((x + w) * scale_x + preview["x"])
    cy2 = round((y + h) * scale_y + preview["y"])
    cw, ch = cx2 - cx1, cy2 - cy1

    return cx1, cy1, cw, ch

def load_product_zones(camera_mac, shelf_id, shelf_region_camera):
    if not camera_mac or not shelf_id:
        return []

    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.ZONE_CONFIG_JSON}")
    if not os.path.exists(file):
        return []

    try:
        with open(file, "r", encoding="utf-8") as f:
            data = json.load(f)

        cam_h, cam_w = frames.get(camera_mac).shape[:2]
        loaded_rects = []
        for zone in data.get("zones", []):
            region_cam = list(zone["zone_roi"])

            # 轉換為裁切前的圖片座標
            if shelf_region_camera is not None:
                region_cam[0] += shelf_region_camera[0]  # x
                region_cam[1] += shelf_region_camera[1]  # y

            x, y, w, h = camera_to_canvas_coordinate(region_cam, cam_w, cam_h, preview)

            loaded_rects.append({
                "x": x, "y": y, "w": w, "h": h,
                "label": zone["name"],
                "product_id": zone["product_id"],
                "quantity": zone["quantity"]
            })
        return loaded_rects
    except Exception as e:
        return []

def save_product_zone_to_json(frame, shelf_id, rectangles, preview, shelf_region_camera):
    data = {
        "zones": []
    }

    global_id = 1
    cam_h, cam_w = frame.shape[:2]
    for rect in rectangles:
        region = (rect["x"], rect["y"], rect["w"], rect["h"])
        label = rect["label"]
        product_id = rect["product_id"]
        quantity = rect["quantity"]

        x, y, w, h = canvas_to_camera_coordinate(region, cam_w, cam_h, preview)

        # 轉換為裁切成貨架範圍後的圖片座標
        if shelf_region_camera is not None:
            x = x - shelf_region_camera[0]
            y = y - shelf_region_camera[1]

        # json資料
        data["zones"].append({
            "id": global_id,
            "name": label,
            "product_id": product_id,
            "quantity": quantity,
            "zone_roi": [x, y, w, h],
            "zone_area": w * h
        })
        global_id += 1

    # 儲存json檔
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.ZONE_CONFIG_JSON}")
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def save_product_zone_to_img(frame, shelf_id, rectangles, preview, shelf_region_camera):
    if shelf_region_camera is None:
        local_frame = frame.copy()
    else:
        # 根據貨架範圍裁切
        local_frame = crop_frame_by_region(frame, shelf_region_camera)

    cam_h, cam_w = frame.shape[:2]
    for rect in rectangles:
        region = (rect["x"], rect["y"], rect["w"], rect["h"])
        label = rect["label"]

        x, y, w, h = canvas_to_camera_coordinate(region, cam_w, cam_h, preview)

        # 轉換為裁切成貨架範圍後的圖片座標
        if shelf_region_camera is not None:
            x = x - shelf_region_camera[0]
            y = y - shelf_region_camera[1]

        # 圖片資料
        cv2.rectangle(local_frame, (x, y), (x + w, y + h), blue_color, 1)
        cv2.putText(local_frame, label, (x + 2, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, blue_color, 1)

    # 儲存圖檔
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.ZONE_CONFIG_IMG}")
    cv2.imwrite(file, local_frame)

def cancel_product_zoning(event=None):
    global stream_flags, current_camera_mac, draw_mode

    if draw_mode != draw_tool.DRAW_ZONE:
        return

    # 取消綁定滑鼠鍵盤事件
    draw_tool.deinit_draw_tool(video_canvas)
    window.unbind("<Escape>")

    # 清除product zone的框
    video_canvas.delete("grid")

    # 重啟streaming
    stream_flags[current_camera_mac]["streaming"] = True
    update_preview_frame(window)

    draw_mode = draw_tool.DRAW_NONE

    zone_btn.config(
        text="Product Zoning",
        bg="#FF5722"
    )

    if event:  # Cancel by Esc
        message_label.config(text=f"Product zoning is canceled")

def disable_zone_btn():
    zone_btn.config(state="disabled")

def enable_zone_btn():
    zone_btn.config(state="normal")

def find_all_objects_in_area(roi, objects, conf_threshold=0):
    sx, sy, sw, sh = roi
    total_area = 0
    rois = []

    for _, obj in objects.iterrows():
        # 忽略辨識信心度不足的物件
        conf = float(obj['confidence']) if 'confidence' in obj else float(obj.get('conf', 0.0))
        if conf < conf_threshold:
            continue
        # 判斷物件中心點是否在ROI內
        ox1, oy1, ox2, oy2 = int(obj['xmin']), int(obj['ymin']), int(obj['xmax']), int(obj['ymax'])
        cx = (ox1 + ox2) / 2
        cy = (oy1 + oy2) / 2
        if not (sx <= cx <= (sx + sw) and sy <= cy <= (sy + sh)):
            continue

        # 將物件存入此區域
        if ox2 > ox1 and oy2 > oy1:
            area = (ox2 - ox1) * (oy2 - oy1)
            total_area += area
            rois.append((ox1, oy1, ox2, oy2))

    return total_area, rois

def calculate_base_area(frame, zones, objects):
    results = {}
    for zone in zones:
        zone_roi = zone['zone_roi']
        # 計算每個product zone內所有物件的區域以及總面積
        base_area, base_roi = find_all_objects_in_area(zone_roi, objects, 0.5)

        if base_area > 0:
            # json資料
            base_roi_list = [
                [x1, y1, (x2 - x1), (y2 - y1)] for x1, y1, x2, y2 in base_roi
            ]
            results[zone['id']] = {
                "id": zone['id'],
                "name": zone['name'].strip(),
                "product_id": zone['product_id'],
                "quantity": zone['quantity'],
                "base_roi": base_roi_list,
                "base_area": base_area
            }
            # 圖片資料
            for x1, y1, x2, y2 in base_roi:
                cv2.rectangle(frame, (x1, y1), (x2, y2), blue_color, 1)
                cv2.putText(frame, zone['name'], (x1+2, y1-4), cv2.FONT_HERSHEY_SIMPLEX, 0.6, blue_color, 1)
    return results

def draw_object_boxes(frame, objects, with_confidence=False):
    # 在frame上畫框及標示信心度
    if objects is not None and len(objects) > 0:
        for _, obj in objects.iterrows():
            x1, y1, x2, y2 = int(obj['xmin']), int(obj['ymin']), int(obj['xmax']), int(obj['ymax'])
            conf = float(obj['confidence']) if 'confidence' in obj else float(obj.get('conf', 0.0))
            if conf > 0.5:
                sku_color = green_color
            else:
                sku_color = red_color
            cv2.rectangle(frame, (x1, y1), (x2, y2), sku_color, 1)
            if with_confidence == True:
                text = f"{conf:.2f}"
                cv2.putText(frame, text, (x1+2, y1-4), cv2.FONT_HERSHEY_SIMPLEX, 0.6, sku_color, 1)

def create_init_profile(frame, shelf_id, shelf_region_camera):
    if not shelf_id:
        return

    if shelf_region_camera is None:
        local_frame = frame.copy()
    else:
        # 根據貨架範圍裁切
        local_frame = crop_frame_by_region(frame, shelf_region_camera)

    # 物件辨識
    objects = object_detector.detect_object(local_frame)
    if objects is None or len(objects) == 0:
        message_label.config(text=f"Shelf {shelf_id} detects no object")
        return

    # 儲存原始圖檔
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.INIT_IMG}")
    cv2.imwrite(file, local_frame)

    # 儲存物件辨識結果圖檔
    object_frame = local_frame.copy()
    draw_object_boxes(object_frame, objects, with_confidence=True)
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.INIT_OBJECT_IMG}")
    cv2.imwrite(file, object_frame)


    # 分析重疊區域
    profile_frame = local_frame.copy()
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.ZONE_CONFIG_JSON}")
    with open(file, 'r', encoding='utf-8') as f:
        zones = json.load(f)["zones"]
    results = calculate_base_area(profile_frame, zones, objects)

    # 儲存init profile json檔
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.INIT_PROFILE_JSON}")
    with open(file, "w", encoding='utf-8') as f:
        json.dump(results, f, indent=4, ensure_ascii=False)

    # 儲存init profile圖檔
    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.INIT_PROFILE_IMG}")
    cv2.imwrite(file, profile_frame)

    message_label.config(
        text=f"Shelf {shelf_id} detects {len(objects)} object\n"
              "Init profile is saved"
    )

def product_zoning(camera_mac, shelf_id):
    global frames, stream_flags, current_camera_mac, draw_mode, rectangles
    global preview

    if not camera_mac or not shelf_id:
        return

    current_frame = frames.get(camera_mac)
    if current_frame is None:
        return

    current_camera_mac = camera_mac   # 當按Esc取消時無法取得camera_mac, 因此需紀錄給cancel_product_zoning函數使用 

    shelf_region_camera, shelf_region_canvas = load_shelf_region(shelf_id)

    if draw_mode != draw_tool.DRAW_ZONE:  # Start editing product zone
        stream_flags[camera_mac]["streaming"] = False
        draw_mode = draw_tool.DRAW_ZONE
        rectangles = load_product_zones(camera_mac, shelf_id, shelf_region_camera)

        # 如果沒有預設的區域設定，啟動自動辨識分區
        '''
        if len(rectangles) == 0:
            analyzer = SmartShelfAnalyzer()
            result = analyzer.process_shelf(current_frame)

            cam_h, cam_w = current_frame.shape[:2]
            for zone in result.get("zones", []):
                roi = zone["zone_roi"]
                x, y, w, h = camera_to_canvas_coordinate(roi, cam_w, cam_h, preview)
                rectangles.append({
                    "x": x, "y": y, "w": w, "h": h,
                    "label": None,
                    "product_id": None,
                    "quantity": None
                })
        '''

        # 綁定滑鼠鍵盤事件
        shared_state = {
            "rectangles": rectangles,
            "draw_mode": draw_mode,
            "preview": preview,
            "shelf_region_canvas": shelf_region_canvas
        }
        draw_tool.init_draw_tool(video_canvas, shared_state, disable_zone_btn, enable_zone_btn)
        window.bind("<Escape>", cancel_product_zoning)

        # 若有讀取到設定，重繪到畫布上
        if len(rectangles) > 0:
            draw_tool.redraw_all_grids(rectangles)

        zone_btn.config(
            text="Finish",
            bg="#4CAF50"
        )

        message_label.config(
            text="Start product zoning\n"
                 "- Left-drag to draw zone\n"
                 "- Right-click to delete zone\n"
                 "- Press Esc to cancel"
        )
    else:  # Finish editing product zone
        if len(rectangles) > 0:
            save_product_zone_to_json(current_frame, shelf_id, rectangles, preview, shelf_region_camera)
            save_product_zone_to_img(current_frame, shelf_id, rectangles, preview, shelf_region_camera)
            cancel_product_zoning()
            # Create init profile
            threading.Thread(
                target=create_init_profile,
                args=(current_frame, shelf_id, shelf_region_camera),
                daemon=True
            ).start()

# =========================
# 貨架分析
# =========================
def get_overlap_area(roi, objects):
    sx, sy, sw, sh = roi
    best_area = 0
    best_x1 = 0
    best_y1 = 0
    best_x2 = 0
    best_y2 = 0

    if objects is not None and len(objects) > 0:
        for _, obj in objects.iterrows():
            ox1, oy1, ox2, oy2 = int(obj['xmin']), int(obj['ymin']), int(obj['xmax']), int(obj['ymax'])
            # 計算交集
            ix1, iy1 = max(sx, ox1), max(sy, oy1)
            ix2, iy2 = min(sx + sw, ox2), min(sy + sh, oy2)
            if ix2 > ix1 and iy2 > iy1:
                area = (ix2 - ix1) * (iy2 - iy1)
                if (area > best_area):
                    best_area = area
                    best_x1 = ix1
                    best_y1 = iy1
                    best_x2 = ix2
                    best_y2 = iy2

    return best_area, best_x1, best_y1, best_x2, best_y2

def calculate_zone_status(zone, objects, init_profile):
    id = zone['id']
    key = str(id)

    if not init_profile or key not in init_profile:
        return None

    name = zone['name'].strip()
    product_id = zone['product_id']
    quantity = zone['quantity']
    zone_roi = zone['zone_roi']
    zone_area = zone['zone_area']
    base_roi = init_profile[key]['base_roi']
    base_area = init_profile[key]['base_area']
    inventory_qty = db.get_store_stock_by_product_id(product_id)

    if base_area <= 0:
        return None

    # 獲取每個base area與物件的最大重疊區域與面積
    live_area = 0
    live_roi = []
    for roi in base_roi:
        area, x1, y1, x2, y2 = get_overlap_area(roi, objects)
        live_area += area
        live_roi.append((x1, y1, (x2 - x1), (y2 - y1)))

    occupancy = live_area / base_area

    if occupancy < config.OOS_THRESHOLD:
        status = "OOS"
    elif occupancy < config.LOS_THRESHOLD:
        status = "LOS"
    else:
        status = "FULL"

    return {
        "id": id,
        "name": name,
        "product_id": product_id,
        "quantity": quantity,
        "zone_roi": zone_roi,
        "zone_area": zone_area,
        "base_roi": base_roi,
        "base_area": base_area,
        "live_roi": live_roi,
        "live_area": live_area,
        "occupancy": occupancy,
        "status": status,
        "inventory_qty": inventory_qty,
    }

def shelf_analysis(camera_mac, shelf_id):
    global frames

    if not camera_mac or not shelf_id:
        return

    # 紀錄上次的預估商品總數, 紀錄因貨架遮蔽而跳過的次數
    if not hasattr(shelf_analysis, f"state"):
        shelf_analysis.state = {}

    if camera_mac not in shelf_analysis.state:
        shelf_analysis.state[camera_mac] = {
            "last_stock_count": None,
            "last_oos_zones": set(),
            "last_los_zones": set(),
            "skip_history": []
        }

    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.INIT_PROFILE_JSON}")
    if os.path.isfile(file):
        with open(file, 'r', encoding='utf-8') as f:
            init_profile = json.load(f)
    else:
        message_label.config(text=f"Cannot find shelf {shelf_id} init profile")
        return

    file = os.path.join(config.PROFILE_DIR, f"{shelf_id}_{config.ZONE_CONFIG_JSON}")
    if os.path.isfile(file):
        with open(file, 'r', encoding='utf-8') as f:
            zone_config = json.load(f)
            zones = zone_config["zones"]
    else:
        message_label.config(text=f"Cannot find shelf {shelf_id} zone config file")
        return

    current_frame = frames.get(camera_mac)
    if current_frame is None:
        message_label.config(text="No frame")
        return

    shelf_region_camera, _ = load_shelf_region(shelf_id)
    if shelf_region_camera is None:
        frame = current_frame.copy()
    else:
        # 根據貨架範圍裁切
        frame = crop_frame_by_region(current_frame, shelf_region_camera)

    # 偵測相機傾斜角度
    angle = tilt_detector.detect_angle(frame)
    if angle is None:
        message_label.config(text=f"Shelf {shelf_id} cannot detect tilt angle")
    elif abs(angle) >= config.TILT_ANGLE_THRESHOLD:
        current_camera_status = db.get_camera_status_by_mac_addr(camera_mac)
        if current_camera_status is not None and current_camera_status == "online":
            message_label.config(text=f"Shelf {shelf_id} is tilted {angle} degrees")
            db.update_camera_status(camera_mac, "tilted")
        return
    else:
        current_camera_status = db.get_camera_status_by_mac_addr(camera_mac)
        if current_camera_status is not None and current_camera_status == "tilted":
            db.update_camera_status(camera_mac, "online")

    # 物件辨識
    objects = object_detector.detect_object(frame)
    message_label.config(text=f"Shelf {shelf_id} detects {len(objects)} objects")

    # 分析重疊區域
    map_frame = frame.copy()
    result = {}
    for zone in zones:
        res = calculate_zone_status(zone, objects, init_profile)
        # 跳過在init profile時就沒有物件的區域
        if res is None:
            continue

        result[str(zone["id"])] = res

        # 畫出base roi藍框及標註類別名稱
        for x, y, w, h in res['base_roi']:
            cv2.rectangle(map_frame, (x, y), (x + w, y + h), blue_color, 1)
            cv2.putText(map_frame, res['name'], (x + 2, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.6, blue_color, 1)
        # 畫出live roi綠框
        for x, y, w, h in res['live_roi']:
            cv2.rectangle(map_frame, (x, y), (x + w, y + h), green_color, 1)

    # 計算預估商品總數
    stock_count = 0
    for item in result.values():
        stock_count += round(item['quantity'] * item['occupancy'])

    # 若商品總數忽然大量減少就不儲存資料
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    last_stock_count = shelf_analysis.state[camera_mac]["last_stock_count"]
    if last_stock_count is not None:
        if (last_stock_count - stock_count) > config.OCCULSION_THRESHOLD:
            shelf_analysis.state[camera_mac]["skip_history"].append(stock_count)
            # 限制 skip_history 只存放最新的 10 筆資料
            if len(shelf_analysis.state[camera_mac]["skip_history"]) > 10:
                shelf_analysis.state[camera_mac]["skip_history"].pop(0)  #移除最舊的一筆資料

            skip_history = shelf_analysis.state[camera_mac]["skip_history"]
            # 計算判定為非遮蔽所需要的筆數, 6~10: 3筆, 11~15: 4筆 ... 41+: 10筆
            accept_threshold = min(math.ceil((last_stock_count - stock_count) / 5) + 1, 10)

            if len(skip_history) >= accept_threshold:
                latest_n_skip_history = skip_history[-accept_threshold:]
                if (max(latest_n_skip_history) - min(latest_n_skip_history)) <= 1:
                    # 若 skip_history 內的數值穩定(最大與最小誤差在1以內), 代表不是遮蔽造成, 強制儲存貨架分析結果
                    message_label.config(text=f"Shelf {shelf_id} occlusion detected. Accepted result.")
                else:
                    message_label.config(text=f"Shelf {shelf_id} occlusion detected. Wait for result stable.")
                    return
            else:
                message_label.config(text=f"Shelf {shelf_id} occlusion detected. Skipped result.")
                return
    # 遮蔽事件結束, 清空遮蔽歷史紀錄
    shelf_analysis.state[camera_mac]["skip_history"] = []

    # 建立每個shelf的資料夾, detect_back_row_missing 會使用到
    shelf_dir = os.path.join(config.HISTORY_DIR, str(shelf_id))
    if not os.path.exists(shelf_dir):
        os.makedirs(shelf_dir)

    # 檢查後排缺貨，並存入資料庫
    brm_items = missing_detector.detect_back_row_missing(shelf_id, ts, result)

    # 統計 OoS/LoS/BRM 的區域名稱
    current_oos_zones = {item['name'] for item in result.values() if "OOS" in item['status']}
    current_los_zones = {item['name'] for item in result.values() if "LOS" in item['status']}
    current_brm_zones = {item['name'] for item in brm_items}

    # 取得上次的 OoS/LoS/BRM 區域名稱
    last_oos_zones = shelf_analysis.state[camera_mac]["last_oos_zones"]
    last_los_zones = shelf_analysis.state[camera_mac]["last_los_zones"]

    # 如果商品總數沒有大變化且 OoS/LoS 區域與上次完全相同且沒有 BRM，則不儲存資料
    if last_stock_count is not None and \
        abs(stock_count - last_stock_count) <= 1 and \
        current_oos_zones == last_oos_zones and \
        current_los_zones == last_los_zones and \
        len(current_brm_zones) == 0:
        return

    shelf_analysis.state[camera_mac]["last_stock_count"] = stock_count
    shelf_analysis.state[camera_mac]["last_oos_zones"] = current_oos_zones
    shelf_analysis.state[camera_mac]["last_los_zones"] = current_los_zones

    # 存入資料庫
    db.add_shelf_records(shelf_id, ts, result)

    # 儲存json檔
    path = os.path.join(shelf_dir, f"{ts}.json")
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=4, ensure_ascii=False)

    # 儲存物件辨識結果圖檔
    object_frame = frame.copy()
    draw_object_boxes(object_frame, objects, with_confidence=True)
    file = os.path.join(shelf_dir, f"{ts}_object.jpg")
    cv2.imwrite(file, object_frame)

    # 儲存base roi框與live roi框的圖檔
    path = os.path.join(shelf_dir, f"{ts}_roi.jpg")
    cv2.imwrite(path, map_frame)

    # 產生商品狀態圖檔
    status_frame = frame.copy()
    # 繪製警告框
    for item in result.values():
        # 警告框
        status = item.get("status", "")
        name = item.get("name")
        if "OOS" in status:
            color = red_color
        elif "LOS" in status:
            color = yellow_color
        elif name in current_brm_zones:
            color = purple_color
        else:  # status == "FULL"
            continue
        x, y, w, h = item.get("zone_roi")
        cv2.rectangle(status_frame, (x, y), (x + w, y + h), color, 3)
        # 標註類別名稱
        (tw, th), _ = cv2.getTextSize(name, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
        cv2.rectangle(status_frame, (x, y), (x + tw + 10, y - th - 10), color, -1)
        cv2.putText(status_frame, name, (x + 5, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.8, black_color, 2)

    # 儲存顯示於UI的圖檔
    path = os.path.join(shelf_dir, f"{ts}_ui.jpg")
    cv2.imwrite(path, status_frame)

def monitor_loop(interval, cameras_info):
    global monitor_event

    while monitor_event.is_set():
        for camera_mac, _, shelf_id in cameras_info:
            countdown_label.config(text=f"Analyzing shelf {shelf_id}...")
            shelf_analysis(camera_mac, shelf_id)

        # 每秒檢查一次是否被停止
        countdown = interval
        while countdown > 0 and monitor_event.is_set():
            # 更新倒數顯示
            countdown_label.config(
                text=f"Next analysis starts in {countdown} seconds"
            )
            time.sleep(1)
            countdown -= 1

        if not monitor_event.is_set():
            break

def toggle_monitor():
    global monitor_thread, monitor_event, is_monitoring

    if not is_monitoring:
        # 讀取監控間隔
        try:
            interval = int(monitor_interval_var.get())
            if interval <= 0:
                raise ValueError
        except ValueError:
            message_label.config(text="Interval must be a positive integer")
            return
        # 開始監控
        monitor_event.set()
        cameras_info = db.get_cameras_info_by_enable(True)
        monitor_thread = threading.Thread(
            target=monitor_loop,
            args=(interval, cameras_info,),
            daemon=True
        )
        monitor_thread.start()

        is_monitoring = True
        monitor_btn.config(text="Stop Monitor")
        countdown_label.config(text="Shelf monitor started")
    else:
        # 停止監控
        monitor_event.clear()
        is_monitoring = False
        monitor_btn.config(text="Start Monitor")
        countdown_label.config(text="Shelf monitor stopped")
        message_label.config(text="")


# =========================
# 透過RTSP串流或HTTP擷取畫面
# =========================
def grab_frame_loop(camera):
    global frames, stream_flags

    mac = camera["mac_addr"]
    ip = camera["ip_addr"]

    cap = None
    if config.PROTOCOL == "RTSP":
        cap = cv2.VideoCapture(f"rtsp://{ip}:554")
        if not cap.isOpened():
            print("RTSP open failed")
            return

    while True:
        if not stream_flags[mac]["streaming"]:
            time.sleep(0.1)
            continue

        if config.PROTOCOL == "RTSP":
            # RTSP即時串流相機畫面
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue
        elif config.PROTOCOL == "HTTP":
            # 每幾秒擷取一次相機畫面
            now = time.time()
            last_time = stream_flags[mac]["last_http_fetch_time"]
            if now - last_time < config.HTTP_PREVIEW_INTERVAL:
                time.sleep(0.1)
                continue

            try:
                resp = requests.get(f"http://{ip}/", timeout=2)
                jpg = np.frombuffer(resp.content, dtype=np.uint8)
                frame = cv2.imdecode(jpg, cv2.IMREAD_COLOR)
                stream_flags[mac]["last_http_fetch_time"] = now
                # 成功取得畫面後，將相機狀態設為 online
                current_camera_status = db.get_camera_status_by_mac_addr(mac)
                if current_camera_status is not None and current_camera_status == "offline":
                    db.update_camera_status(mac, "online")
            except Exception as e:
                print("HTTP fetch error:", e)
                # 若超過 10 秒都沒成功取得畫面，則將相機狀態設為 offline
                if time.time() - last_time > 10:
                    db.update_camera_status(mac, "offline")
                time.sleep(config.HTTP_PREVIEW_INTERVAL)
                continue

        if frame is None:
            continue

        if config.SCREEN_ROTATION == "cw90":
            frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif config.SCREEN_ROTATION == "ccw90":
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

        frames[mac] = frame

    if cap:
        cap.release()

# =========================
# 更新預覽畫面
# =========================
def update_preview_frame(window):
    global frames, stream_flags, video_canvas
    global preview, cur_shelf_region_camera

    camera_mac = camera_mac_var.get()

    if not stream_flags[camera_mac]["streaming"]:
        return

    current_frame = frames.get(camera_mac)
    if current_frame is not None:
        if config.SCREEN_ROTATION == "none":
            preview["w"] = config.PREVIEW_WIDTH
            preview["h"] = config.PREVIEW_HEIGHT
        else:
            preview["w"] = config.PREVIEW_HEIGHT
            preview["h"] = config.PREVIEW_WIDTH

        preview_frame = current_frame.copy()
        # 畫出貨架範圍
        if cur_shelf_region_camera is not None:
            x, y, w, h = cur_shelf_region_camera
            cv2.rectangle(preview_frame, (x, y), (x + w, y + h), blue_color, 2)
            cv2.putText(preview_frame, "Shelf Region", (x + 5, y + 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, blue_color, 2)
        preview_frame = cv2.resize(preview_frame, (preview["w"], preview["h"]))
        img = Image.fromarray(cv2.cvtColor(preview_frame, cv2.COLOR_BGR2RGB))
        imgtk = ImageTk.PhotoImage(image=img)

        video_canvas.imgtk = imgtk
        canvas_w = video_canvas.winfo_width()
        canvas_h = video_canvas.winfo_height()
        if config.SCREEN_ROTATION == "none":
            # 垂直置中
            preview["x"] = 0
            preview["y"] = (canvas_h - preview["h"]) // 2
        else:
            # 水平置中
            preview["x"] = (canvas_w - preview["w"]) // 2
            preview["y"] = 0
        video_canvas.create_image(preview["x"], preview["y"], anchor="nw", image=imgtk)

    window.after(30, lambda: update_preview_frame(window))

def clear_preview_frame():
    global video_canvas

    # 清掉舊畫面
    if video_canvas is not None:
        video_canvas.delete("all")

# =========================
# 相機設置
# =========================
def on_save_camera_clicked(db, camera_mac, camera_ip, aisle, shelf_id, enable):
    db.add_camera(camera_mac, camera_ip, aisle, shelf_id, enable)

def on_camera_change(*args, cameras):
    global cur_shelf_region_camera

    clear_preview_frame()
    camera_mac = camera_mac_var.get()
    if camera_mac is not None:
        camera = next((cam for cam in cameras if cam["mac_addr"] == camera_mac), None)
        if camera:
            info = db.get_camera_info_by_mac_addr(camera["mac_addr"])
            if info and len(info) == 3:
                aisle, shelf_id, camera_enable = info
            else:
                aisle, shelf_id, camera_enable = None, None, False
            # Aisle
            aisle_entry.delete(0, tk.END)
            if aisle is not None:
                aisle_entry.insert(0, aisle)
            # Shelf ID
            shelf_id_entry.delete(0, tk.END)
            if shelf_id is not None:
                cur_shelf_region_camera, _ = load_shelf_region(shelf_id)   # 讀取貨架區域
                shelf_id_entry.insert(0, shelf_id)
            # Camera enable
            camera_enabled_var.set(camera_enable)

def create_camera_menu(cameras):
    # 清空menu
    menu = camera_menu["menu"]
    menu.delete(0, "end")

    # 重設變數
    camera_mac_var.set("")
    camera_ip_var.set("")
    camera_label_var.set("")

    # 建立camera選項
    for cam in cameras:
        label = f"{cam['mac_addr']} ({cam['ip_addr']})"
        menu.add_command(
            label=label,
            command=lambda cam_mac=cam["mac_addr"], cam_ip=cam["ip_addr"], cam_label=label: (
                camera_mac_var.set(cam_mac),
                camera_ip_var.set(cam_ip),
                camera_label_var.set(cam_label)
            )
        )

def disable_all_offline_cameras(cameras):
    # 取得目前偵測到的相機mac_addr
    online_mac_addrs = {cam["mac_addr"] for cam in cameras}
    mac_addr_list = db.get_camera_mac_addr_list()
    for mac_addr in mac_addr_list:
        # 如果資料庫中的mac_addr不在目前偵測到的列表中
        if mac_addr not in online_mac_addrs:
            db.set_enable_by_camera_mac(mac_addr, False)

def detect_camera():
    detected_cameras = [
        {
            "mac_addr": "aa:bb:cc:dd:ee:ff",
            "ip_addr": "192.168.40.19"
        },
        {
            "mac_addr": "11:22:33:44:55:66",
            "ip_addr": "192.168.40.18"
        },
        {
            "mac_addr": "77:88:99:00:aa:bb",
            "ip_addr": "192.168.40.16"
        }
    ]

    return detected_cameras

# =========================
# Main
# =========================
if __name__ == "__main__":
    object_detector.load_model()

    # 建立所需的資料夾
    if not os.path.exists(config.PROFILE_DIR):
        os.makedirs(config.PROFILE_DIR)
    if not os.path.exists(config.HISTORY_DIR):
        os.makedirs(config.HISTORY_DIR)

    # 建立Tkinter UI
    window = tk.Tk()
    window.title("Shelf Monitor")
    window.geometry("1358x905")

    header = tk.Label(window, text="Smart Shelf Demo",
                      font=("Courier New", 16, "bold"))
    header.pack(pady=10)

    main_frame = tk.Frame(window)
    main_frame.pack(fill="both", expand=True, padx=10, pady=10)
    main_frame.grid_rowconfigure(0, weight=1)
    main_frame.grid_columnconfigure(0, weight=0)  # 相機設置，固定寬
    main_frame.grid_columnconfigure(1, weight=1)  # 影像預覽
    main_frame.grid_columnconfigure(2, weight=0)  # 控制面板，固定寬

    # 左側：相機設置
    camera_panel = tk.Frame(main_frame, width=260)
    camera_panel.grid(row=0, column=0, sticky="nsw")
    camera_panel.pack_propagate(False)

    # 相機選單
    tk.Label(camera_panel, text="Camera Selection", font=("Courier New", 12)).pack(anchor="w", pady=5)
    camera_mac_var = tk.StringVar()
    camera_ip_var = tk.StringVar()
    camera_label_var = tk.StringVar()
    camera_menu = tk.OptionMenu(camera_panel, camera_label_var, ())
    camera_menu.pack(anchor="w", pady=(0, 5))
    cameras = detect_camera()
    disable_all_offline_cameras(cameras)
    create_camera_menu(cameras)

    # 走道資訊
    aisle_var = tk.StringVar()
    aisle_frame = tk.Frame(camera_panel)
    aisle_frame.pack(anchor="w")
    tk.Label(
        aisle_frame,
        text="Aisle",
        anchor="w",
        width=8
    ).pack(side=tk.LEFT)
    aisle_entry = tk.Entry(
        aisle_frame,
        textvariable=aisle_var,
        width=6
    )
    aisle_entry.pack(side=tk.LEFT)

    # 貨架編號
    shelf_id_var = tk.StringVar()
    shelf_id_frame = tk.Frame(camera_panel)
    shelf_id_frame.pack(anchor="w")
    tk.Label(
        shelf_id_frame,
        text="Shelf ID",
        anchor="w",
        width=8
    ).pack(side=tk.LEFT)
    shelf_id_entry = tk.Entry(
        shelf_id_frame,
        textvariable=shelf_id_var,
        width=6
    )
    shelf_id_entry.pack(side=tk.LEFT)

    # 啟用checkbox
    camera_enabled_var = tk.BooleanVar(value=False)
    camera_enabled_frame = tk.Frame(camera_panel)
    camera_enabled_frame.pack(anchor="w")
    camera_enable_checkbox = tk.Checkbutton(
        camera_enabled_frame,
        text="Enable",
        variable=camera_enabled_var
    ).pack(side=tk.LEFT)

    # 儲存按鈕
    save_camera_btn = tk.Button(
        camera_panel,
        text="Save",
        command=lambda: on_save_camera_clicked(
            db=db,
            camera_mac=camera_mac_var.get(),
            camera_ip=camera_ip_var.get(),
            aisle=aisle_entry.get(),
            shelf_id=shelf_id_entry.get(),
            enable=camera_enabled_var.get()
        ),
        width=5
    )
    save_camera_btn.pack(anchor="w", pady=5)

    # 建立完aisle_entry, shelf_id_entry, save_camera_btn才能註冊on_camera_change
    camera_mac_var.trace_add(
        "write",
        lambda *args: on_camera_change(
            *args,
            cameras=cameras
        )
    )
    # 預設選擇第一個相機
    if cameras is not None:
        first_cam = next(iter(cameras))
        camera_mac_var.set(first_cam["mac_addr"])
        camera_ip_var.set(first_cam["ip_addr"])
        camera_label_var.set(f'{first_cam["mac_addr"]} ({first_cam["ip_addr"]})')


    # 中間：影像預覽
    preview_frame = tk.Frame(main_frame, padx=10)
    preview_frame.grid(row=0, column=1, sticky="nsew")

    # 旋轉選項
    rotate_radio_btn = tk.Frame(preview_frame)
    rotate_radio_btn.pack(fill="x", pady=5)

    def set_rotate():
        config.SCREEN_ROTATION = rotate_var.get()

    rotate_var = tk.StringVar(value=config.SCREEN_ROTATION)
    tk.Radiobutton(rotate_radio_btn, text="No rotation", variable=rotate_var,
                value="none", command=set_rotate).pack(side="left", expand=True)
    tk.Radiobutton(rotate_radio_btn, text="Rotate 90°", variable=rotate_var,
                value="cw90", command=set_rotate).pack(side="left", expand=True)
    tk.Radiobutton(rotate_radio_btn, text="Rotate -90°", variable=rotate_var,
                value="ccw90", command=set_rotate).pack(side="left", expand=True)

    # 影像預覽
    video_canvas = tk.Canvas(preview_frame, bg="black")
    video_canvas.pack(fill="both", expand=True)


    # 右側：控制面板
    side_panel = tk.Frame(main_frame, width=240)
    side_panel.grid(row=0, column=2, sticky="nse")

    # 設定貨架範圍
    shelf_region_btn = tk.Button(
        side_panel,
        text="Set Shelf Region",
        command=lambda: set_shelf_region(
            camera_mac_var.get(),
            shelf_id_var.get()
        ),
        font=("Courier New", 14),
        bg="#FF5722",
        fg="white",
        height=2,
        width=20
    )
    shelf_region_btn.pack(padx=5, pady=5)

    # 開始/結束規劃商品區域
    zone_btn = tk.Button(
        side_panel,
        text="Product Zoning",
        command=lambda: product_zoning(
            camera_mac_var.get(),
            shelf_id_var.get()
        ),
        font=("Courier New", 14),
        bg="#FF5722",
        fg="white",
        height=2,
        width=20
    )
    zone_btn.pack(padx=5, pady=5)

    # 開始/停止貨架監控
    monitor_btn = tk.Button(
        side_panel,
        text="Start Monitor",
        command=toggle_monitor,
        font=("Courier New", 14),
        bg="#FF5722",
        fg="white",
        height=2,
        width=20
    )
    monitor_btn.pack(padx=5, pady=5)

    # 貨架監控間隔輸入
    monitor_interval_var = tk.StringVar(value=config.DEFAULT_MONITOR_INTERVAL)
    interval_frame = tk.Frame(side_panel)
    interval_frame.pack(padx=5)
    tk.Label(
        interval_frame,
        text="Monitor interval (sec):"
    ).pack(side=tk.LEFT)
    interval_entry = tk.Entry(
        interval_frame,
        textvariable=monitor_interval_var,
        width=6
    )
    interval_entry.pack(side=tk.LEFT)

    # 貨架監控倒數訊息
    countdown_label = tk.Label(
        side_panel
    )
    countdown_label.pack(padx=5, pady=5)

    # 狀態訊息
    message_label = tk.Label(
        side_panel,
        text="",
        font=("Courier New", 12),
        anchor="w",
        justify="left",
        fg="black",
        wraplength=240
    )
    message_label.pack(pady=5, fill="x")

    # 持續擷取相機畫面並更新在current_frame變數
    for camera in cameras:
        mac = camera["mac_addr"]
        stream_flags[mac] = {
            "streaming": True,
            "last_http_fetch_time": 0.0
        }
        threading.Thread(
            target=grab_frame_loop,
            args=(camera,),
            daemon=True
        ).start()
    update_preview_frame(window)

    window.mainloop()
