import tkinter as tk
from tkinter import ttk
from modules import product_list_tool as pltool

# 畫圖模式
DRAW_NONE = None
DRAW_SHELF = "shelf"
DRAW_ZONE = "zone"

# ====== 由main_group傳入 ======
canvas = None
state = {}
btn_disable_cb = None
btn_enable_cb = None
start_x = start_y = 0
current_rect = None

# =========================
# Init / Deinit
# =========================
def init_draw_tool(video_canvas, shared_state, zone_btn_disable_cb=None, zone_btn_enable_cb=None):
    global canvas, state, btn_disable_cb, btn_enable_cb

    canvas = video_canvas
    state = shared_state
    btn_disable_cb = zone_btn_disable_cb
    btn_enable_cb = zone_btn_enable_cb

    canvas.bind("<Button-1>", on_mouse_down)
    canvas.bind("<B1-Motion>", on_mouse_drag)
    canvas.bind("<ButtonRelease-1>", on_mouse_up)
    canvas.bind("<Button-3>", on_mouse_right_click)

def deinit_draw_tool(video_canvas):
    video_canvas.unbind("<ButtonPress-1>")
    video_canvas.unbind("<B1-Motion>")
    video_canvas.unbind("<ButtonRelease-1>")
    video_canvas.unbind("<Button-3>")

# =========================
# Draw Grid
# =========================
def ask_grid_info(init_values=None):
    popup = tk.Toplevel()
    popup.title("Zone information")

    row_frame = tk.Frame(popup)
    row_frame.pack(padx=10, pady=10)

    # 商品名稱
    tk.Label(row_frame, text="Zone Label").grid(row=0, column=0, sticky="w", padx=(0, 10))
    product_mapping = pltool.get_product_mapping()
    ch_name_list = [item['ch_name'] for item in product_mapping.values()]
    label_var = tk.StringVar()

    # 如果是編輯模式，先預填原本的名稱
    if init_values and init_values.get("label"):
        zone_name = init_values["label"]
        if zone_name in product_mapping:
            label_var.set(product_mapping[zone_name]["ch_name"])

    label_combo = ttk.Combobox(
        row_frame,
        textvariable=label_var,
        values=ch_name_list,
        state="readonly"
    )
    label_combo.grid(row=0, column=1, sticky="w")

    # 商品數量
    def only_number(text):
        return text.isdigit() or text == ""  # 只能是數字或空白
    vcmd = row_frame.register(only_number)
    tk.Label(row_frame, text="Quantity").grid(row=1, column=0, sticky="w", padx=(0, 10))
    quantity_entry = tk.Entry(row_frame, width=10, validate="key", validatecommand=(vcmd, "%P"))

    # 如果是編輯模式，先預填原本的數量
    if init_values and init_values.get("quantity"):
        quantity_entry.insert(0, str(init_values["quantity"]))

    quantity_entry.grid(row=1, column=1, sticky="w")

    result = {"label": None, "product_id": None, "quantity": None}

    def submit(event=None):
        # Label
        ch_name = label_var.get().strip()
        ch_name_to_zone_name = {item['ch_name']: zone_name for zone_name, item in product_mapping.items()}
        label = ch_name_to_zone_name.get(ch_name)
        result["label"] = label
        # Product ID
        product_id = product_mapping[label]["product_id"]
        if product_id is None:
            return
        result["product_id"] = product_id
        # Quantity
        try:
            quantity = int(quantity_entry.get())
            if (quantity > 0):
                result["quantity"] = quantity
            else:
                return
        except ValueError:
            return
        popup.destroy()

    tk.Button(row_frame, text="OK", command=submit).grid(row=2, column=0, columnspan=2, pady=10)

    # 按Enter等於按OK按鈕
    popup.bind("<Return>", submit)

    popup.wait_window()
    return result

def draw_grid(rect):
    x, y, w, h = rect["x"], rect["y"], rect["w"], rect["h"]
    label = rect.get("label", "")
    quantity = rect.get("quantity", "")

    # 外框
    canvas.create_rectangle(
        x, y, x + w, y + h,
        outline="lime",
        width=2,
        tags="grid"
    )
    # 商品名稱與數量
    if label and quantity:
        canvas.create_text(
            x + 2, y + 2,
            anchor="nw",
            text=f"{label}, {quantity}",
            fill="lime",
            font=("Arial", 10),
            tags="grid"
        )

def redraw_all_grids(rectangles):
    canvas.delete("grid")
    for rect in rectangles:
        draw_grid(rect)

def find_rectangle_at(rectangles, x, y):
    for index in reversed(range(len(rectangles))):
        rect = rectangles[index]
        if rect["x"] <= x <= rect["x"] + rect["w"] and \
           rect["y"] <= y <= rect["y"] + rect["h"]:
            return index
    return None

# =========================
# Mouse Events
# =========================
def on_mouse_down(event):
    global start_x, start_y, current_rect

    if state["draw_mode"] in (DRAW_SHELF, DRAW_ZONE):
        start_x, start_y = event.x, event.y
        current_rect = None

def on_mouse_drag(event):
    global start_x, start_y, current_rect

    if state["draw_mode"] in (DRAW_SHELF, DRAW_ZONE):
        if current_rect:
            canvas.delete(current_rect)

        x1, y1 = start_x, start_y
        x2, y2 = event.x, event.y

        current_rect = canvas.create_rectangle(
            x1, y1, x2, y2,
            outline="yellow", width=2
        )

def on_mouse_up(event):
    global start_x, start_y, current_rect

    preview_x = state["preview"]["x"]
    preview_y = state["preview"]["y"]
    preview_w = state["preview"]["w"]
    preview_h = state["preview"]["h"]

    if state["draw_mode"] == DRAW_SHELF:
        x1, y1 = start_x, start_y
        x2, y2 = event.x, event.y

        # 限制框的座標在相機預覽範圍內
        x1 = max(preview_x, min(preview_x + preview_w, x1))
        x2 = max(preview_x, min(preview_x + preview_w, x2))
        y1 = max(preview_y, min(preview_y + preview_h, y1))
        y2 = max(preview_y, min(preview_y + preview_h, y2))

        if abs(x2 - x1) < 10 or abs(y2 - y1) < 10:
            return

        # 清除之前的shelf region框
        canvas.delete("grid")

        # 移除拖拉時的黃框
        if current_rect:
            canvas.delete(current_rect)
            current_rect = None

        rect = {
            "x": min(x1, x2),
            "y": min(y1, y2),
            "w": abs(x2 - x1),
            "h": abs(y2 - y1),
            "label": None
        }
        state["rectangles"].clear()
        state["rectangles"].append(rect)
        draw_grid(rect)

    elif state["draw_mode"] == DRAW_ZONE:
        x1, y1 = start_x, start_y
        x2, y2 = event.x, event.y

        # 檢查是否為點擊且點在現有的框內
        if abs(x2 - x1) < 3 and abs(y2 - y1) < 3:
            index = find_rectangle_at(state["rectangles"], x1, y1)
            if index is not None:
                # 移除拖拉時的黃框
                if current_rect:
                    canvas.delete(current_rect)
                    current_rect = None

                if btn_disable_cb: btn_disable_cb()
                info = ask_grid_info(state["rectangles"][index])
                if btn_enable_cb: btn_enable_cb()

                if info["label"] and info["product_id"] and info["quantity"]:
                    state["rectangles"][index].update({
                        "label": info["label"],
                        "product_id": info["product_id"],
                        "quantity": info["quantity"]
                    })
                    redraw_all_grids(state["rectangles"])
                return

        # 限制框的座標在相機預覽範圍與貨架範圍內
        if state["shelf_region_canvas"] is not None:
            x, y, w, h = state["shelf_region_canvas"]
            x1 = max(x, min(x + w, x1))
            x2 = max(x, min(x + w, x2))
            y1 = max(y, min(y + h, y1))
            y2 = max(y, min(y + h, y2))
        else:
            x1 = max(preview_x, min(preview_x + preview_w, x1))
            x2 = max(preview_x, min(preview_x + preview_w, x2))
            y1 = max(preview_y, min(preview_y + preview_h, y1))
            y2 = max(preview_y, min(preview_y + preview_h, y2))

        if abs(x2 - x1) < 10 or abs(y2 - y1) < 10:
            # 移除拖拉時的黃框
            if current_rect:
                canvas.delete(current_rect)
                current_rect = None
            return

        # popup 輸入
        if btn_disable_cb: btn_disable_cb()
        info = ask_grid_info()
        if btn_enable_cb: btn_enable_cb()

        # 移除拖拉時的黃框
        if current_rect:
            canvas.delete(current_rect)
            current_rect = None

        label = info["label"]
        product_id = info["product_id"]
        quantity = info["quantity"]
        if not label or not product_id or not quantity:
            return

        rect = {
            "x": min(x1, x2),
            "y": min(y1, y2),
            "w": abs(x2 - x1),
            "h": abs(y2 - y1),
            "label": label,
            "product_id": product_id,
            "quantity": quantity
        }
        state["rectangles"].append(rect)
        draw_grid(rect)

def on_mouse_right_click(event):
    if state["draw_mode"] == DRAW_ZONE:
        index = find_rectangle_at(state["rectangles"], event.x, event.y)
        if index is not None:
            del state["rectangles"][index]
            redraw_all_grids(state["rectangles"])