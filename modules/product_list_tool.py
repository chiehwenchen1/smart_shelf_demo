import config
import csv

product_mapping = None

def load_product_mapping():
    mapping = {}

    with open(config.PRODUCT_LIST_CSV_PATH, newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile)
        if "ch_name" not in reader.fieldnames:
            raise KeyError("Cannot find column 'ch_name' in the CSV file")
        if "en_name" not in reader.fieldnames:
            raise KeyError("Cannot find column 'en_name' in the CSV file")
        if "product_id" not in reader.fieldnames:
            raise KeyError("Cannot find column 'product_id' in the CSV file")
        if "zone_name" not in reader.fieldnames:
            raise KeyError("Cannot find column 'zone_name' in the CSV file")

        for row in reader:
            zone_name = row["zone_name"]

            mapping[zone_name] = {
                "ch_name": row["ch_name"],
                "en_name": row["en_name"],
                "product_id": row["product_id"]
            }

    return mapping

def get_product_mapping():
    global product_mapping

    if product_mapping is None:
        product_mapping = load_product_mapping()

    return product_mapping

def get_product_id_by_zone_name(zone_name):
    mapping = get_product_mapping()

    data = mapping.get(zone_name)
    if data is None:
        print(f"Cannot find zone_name = {zone_name} in the product mapping")
        return None

    return data["product_id"]

def get_product_name_by_zone_name(zone_name):
    mapping = get_product_mapping()

    data = mapping.get(zone_name)
    if data is None:
        return None

    if config.LANGUAGE == "ch":
        return data["ch_name"]
    else:
        return data["en_name"]