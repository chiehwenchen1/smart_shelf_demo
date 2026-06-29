import config
from modules import database as db

base_stock_status = None
last_stock_status = None
base_stock_status_by_shelf = {}
last_stock_status_by_shelf = {}

def detect_back_row_missing(shelf_id, timestamp, result):
    global base_stock_status_by_shelf, last_stock_status_by_shelf

    # 從傳入的當前辨識結果計算各商品的預估數量與庫存量
    cur_stock_status = {}
    for data in result.values():
        name = data['name']
        if name not in cur_stock_status:
            cur_stock_status[name] = {
                "est_stock_qty": 0,
                "inventory_qty": 0
            }
        cur_stock_status[name]["est_stock_qty"] += round(data['quantity'] * data['occupancy'])
        cur_stock_status[name]["inventory_qty"] = data.get('inventory_qty') or 0

    if shelf_id not in base_stock_status_by_shelf:
        base_stock_status_by_shelf[shelf_id] = cur_stock_status

    brm_items = []
    if shelf_id in last_stock_status_by_shelf:
        base_stock_status = base_stock_status_by_shelf[shelf_id]
        last_stock_status = last_stock_status_by_shelf[shelf_id]

        for name, stock_status in cur_stock_status.items():
            if name in base_stock_status and name in last_stock_status:
                stock_qty_diff = stock_status['est_stock_qty'] - last_stock_status[name]['est_stock_qty']
                inventory_qty_diff = stock_status['inventory_qty'] - last_stock_status[name]['inventory_qty']
                #print(f"{name} stock_diff: {stock_qty_diff}, inventory_diff: {inventory_qty_diff}")

                # 商品庫存比上次減少，代表商品銷售出去
                if inventory_qty_diff < 0:
                    # 計算從基準點到現在貨架上減少的數目與庫存減少的數目
                    reduced_stock_qty = base_stock_status[name]['est_stock_qty'] - stock_status['est_stock_qty']
                    reduced_inventory_qty = base_stock_status[name]['inventory_qty'] - stock_status['inventory_qty']

                    #print(f"stock: -{reduced_stock_qty}, inventory: -{reduced_inventory_qty}")
                    # 若庫存減少的數目 > 貨架上減少的數目，代表貨架上的實際商品數目應該更少，可能是商品被從後排拿取
                    if (reduced_inventory_qty - reduced_stock_qty) >= config.BACK_ROW_MISSING_THRESHOLD:
                        base_stock_status[name].update(stock_status)
                        inventory_qty = stock_status['inventory_qty']
                        inventory_info = f"{inventory_qty - inventory_qty_diff} -> {inventory_qty}"
                        brm_items.append({
                            "name": name,
                            "inventory_info": inventory_info
                        })
                        db.add_brm_records(shelf_id, timestamp, name, inventory_info)

                # 若貨架的某樣商品補貨或進貨，更新貨架某樣商品的比較基準
                if stock_qty_diff > 0 or inventory_qty_diff > 0:
                    base_stock_status[name].update(stock_status)

    last_stock_status_by_shelf[shelf_id] = cur_stock_status

    #print(brm_items)
    return brm_items