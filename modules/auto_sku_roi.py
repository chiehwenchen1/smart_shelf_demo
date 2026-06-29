import cv2
import numpy as np
import json
import torch
import torch.nn.functional as F
import torchvision.transforms as T
import faiss
import os
import shutil
import sys
from PIL import Image
from pathlib import Path
from ultralytics import YOLO
from datetime import datetime
from collections import defaultdict


YOLO_MODEL_PATH = "./model/run24_best.pt"
DINOV2_PATH = "./dinov2"
INDEX_PATH = "./model/sku_index.faiss"
META_PATH = "./model/sku_metadata.npy"
CONF_THRESHOLD = 0.6
EMBEDDING_THRESHOLD = 0.75


# 圖片前處理（DINOv2 官方推薦）


_index = None
_sku_metadata = None



class SmartShelfAnalyzer:
    def __init__(self):
        self.device = "cpu"  # cuda cpu        
        self.model = YOLO(YOLO_MODEL_PATH)
        self.model.to(self.device)
        
        #device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        # 載入模型架構，設定 pretrained=False 避免自動下載
        self.dinov2 = torch.hub.load(DINOV2_PATH, 'dinov2_vits14', source='local', pretrained=False)

        # 手動載入本地權重檔 (.pth)
        checkpoint_path = os.path.join(DINOV2_PATH, "dinov2_vits14_pretrain.pth")
        self.dinov2.load_state_dict(torch.load(checkpoint_path, map_location=self.device, weights_only=True))

        self.dinov2 = self.dinov2.to(self.device)
        self.dinov2.eval()
        self.transform = T.Compose([
            T.Resize(520),                  
            T.CenterCrop(518),              
            T.ToTensor(),
            T.Normalize(mean=0.485, std=0.229), 
        ])
        
        
        # 門檻值
        self.conf_threshold =CONF_THRESHOLD
        self.embedding_threshold = EMBEDDING_THRESHOLD         
        #自動ROI 時 判斷xy 是否在同一層級左右相鄰
        self.x_gap_threshold = 220 
        self.y_align_threshold = 80        
        self.size_ratio_thr = 0.5        

        self.output_dir = "output_roi"  
        os.makedirs(self.output_dir, exist_ok=True)
       
    def load_database(self, force_reload=False):
        """載入或重新載入 FAISS 索引與 Metadata"""
        global _index, _sku_metadata
        if _index is not None and not force_reload:
            return _index, _sku_metadata

        if os.path.exists(INDEX_PATH) and os.path.exists(META_PATH):
            _index = faiss.read_index(INDEX_PATH)
            _sku_metadata = np.load(META_PATH, allow_pickle=True).tolist()        
        
        else:        
            _index = faiss.IndexFlatIP(384)
            _sku_metadata = []        
    
        return _index, _sku_metadata

    def extract_embedding(self, image: Image.Image) -> np.ndarray:    
        img_tensor = self.transform(image).unsqueeze(0).to(self.device)  # [1, 3, 518, 518]
    
        with torch.no_grad():
            features = self.dinov2(img_tensor)                     # [1, 384]
        
        embedding = F.normalize(features, p=2, dim=1)
        return embedding.cpu().numpy().astype(np.float32)  # [1, 384] → numpy

    def identify_sku(self, crop_img, threshold=0.88):
        candidates = self.identify_topk(crop_img)
        if not candidates:
            return "unknown", "none", 0.0
    
        top = candidates[0]
        if top['score'] >= threshold:
            return top['name'], top['name'], top['score']
        return "unknown", top['name'], top['score']
    

    # 如果要 top-3
    def identify_topk(self, crop_img: Image.Image, k: int = 20):  
        index, sku_metadata = self.load_database()    
        query_emb = self.extract_embedding(crop_img)    
        search_k = k * 3 
        distances, indices = index.search(query_emb, k=min(search_k, len(sku_metadata)))
    
        candidates = []
        seen_skus = set()
    
        for i in range(len(indices[0])):
            idx = int(indices[0][i])
            score = float(distances[0][i])
            sku_name = sku_metadata[idx]        
        
            if sku_name not in seen_skus:
                seen_skus.add(sku_name)
            
                candidates.append({
                    "name": sku_name,
                    "score": score,               
                })
            
            if len(candidates) >= k:
                break
            
        return candidates



    def process_shelf(self, full_img):        
      
        if full_img is None: return {"error": "Image not found"}
        img_rgb = cv2.cvtColor(full_img, cv2.COLOR_BGR2RGB)
       
        results = self.model.predict(full_img, conf=self.conf_threshold, device=self.device, verbose=False)
        
        boxes, crops , yolo_confs = [], [], []
        for r in results:
            if r.boxes is None: continue
            for b in r.boxes:                
                x1, y1, x2, y2 = map(int, b.xyxy[0].tolist())
                conf_val = round(float(b.conf[0]), 2)
                crop_arr = img_rgb[y1:y2, x1:x2]
                if crop_arr.size == 0: continue
                boxes.append((x1, y1, x2, y2))
                crops.append(Image.fromarray(crop_arr).convert("RGB"))
                yolo_confs.append(conf_val)

        sku_list = []
        has_unknown = False
        for i, crop in enumerate(crops):
            final_sku, best_sku, score = self.identify_sku(crop, threshold=self.embedding_threshold)
            if final_sku == "unknown":                
                has_unknown = True
            sku_list.append(final_sku)

        if not boxes: return {"zones": []}
        
        centers = np.array([[(b[0]+b[2])/2, (b[1]+b[3])/2] for b in boxes])
        parent = list(range(len(boxes)))

        def find(i):
            if parent[i] != i: parent[i] = find(parent[i])
            return parent[i]

        def union(i, j):
            root_i, root_j = find(i), find(j)
            if root_i != root_j: parent[root_i] = root_j

        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                dx = abs(centers[i][0] - centers[j][0])
                dy = abs(centers[i][1] - centers[j][1])
                ai = (boxes[i][2]-boxes[i][0]) * (boxes[i][3]-boxes[i][1])
                aj = (boxes[j][2]-boxes[j][0]) * (boxes[j][3]-boxes[j][1])
                size_ratio = min(ai, aj) / (max(ai, aj) + 1e-6)

                if sku_list[i] == sku_list[j] and \
                   dy <= self.y_align_threshold and \
                   dx <= self.x_gap_threshold and \
                   size_ratio >= self.size_ratio_thr:
                    union(i, j)

        groups = defaultdict(list)
        for i in range(len(boxes)):
            groups[find(i)].append(i)

        sku_groups_data = self._draw_results(full_img.copy(), groups, boxes, sku_list)
        
        return sku_groups_data
         

    def _draw_results(self, canvas, groups, boxes, sku_list):
       
        colors = [(0, 255, 0), (255, 165, 0), (255, 0, 255), (0, 255, 255), (255, 255, 0), (0, 0, 255)]
        
        img_save_path = os.path.join(self.output_dir, f"base.png")
        cv2.imwrite(img_save_path, canvas)
       
        sku_groups_data = {"zones": []}

        for gid, idxs in enumerate(groups.values()):
            color = colors[gid % len(colors)]
            gx1 = int(min(boxes[i][0] for i in idxs))
            gy1 = int(min(boxes[i][1] for i in idxs))
            gx2 = int(max(boxes[i][2] for i in idxs))
            gy2 = int(max(boxes[i][3] for i in idxs))
        
            dominant_sku = max(set([sku_list[i] for i in idxs]), key=[sku_list[i] for i in idxs].count)
            
            total_pix = 0

            for i in idxs:
                x1, y1, x2, y2 = boxes[i]
                w = max(0, x2 - x1)
                h = max(0, y2 - y1)
                total_pix += (w * h)
        
        
            w = gx2 - gx1
            h = gy2 - gy1
            sku_groups_data["zones"].append({
                "id": None,
                "name": None,
                "product_id": None,
                "quantity": None,
                "zone_roi": [gx1, gy1, w, h],
                "zone_area": None
            })
            
            cv2.rectangle(canvas, (gx1, gy1), (gx2, gy2), color, 4)
            cv2.putText(canvas, f"{dominant_sku} ({len(idxs)})", (gx1, max(gy1 - 10, 25)), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        img_save_path = os.path.join(self.output_dir, f"res_.png")
        cv2.imwrite(img_save_path, canvas)        

        json_save_path = os.path.join(self.output_dir, f"res_.json")
        with open(json_save_path, "w", encoding="utf-8") as f:
            json.dump(sku_groups_data, f, indent=4, ensure_ascii=False)

        return sku_groups_data
        
  
if __name__ == "__main__":
    if len(sys.argv) > 1:
        
        full_img = cv2.imread( sys.argv[1])        
        analyzer = SmartShelfAnalyzer()        
        result = analyzer.process_shelf(full_img)
        print(result)
    else:
        print("need arg, auto_sku_roi.py img_path")