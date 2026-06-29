import torch
import config

model = None

def load_model():
    global model

    if model is None:
        print("Loading models...")
        model = torch.hub.load(
            config.YOLOV5_REPO_PATH,
            'custom',
            path=config.SKU110K_MODEL_PATH,
            source='local'
        )

def detect_object(frame):
    global model

    load_model()

    # 取得數量
    objects = model(frame).pandas().xyxy[0]
    object_count = len(objects)

    if object_count == 0:
        return []

    return objects