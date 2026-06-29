import cv2
import numpy as np

def detect_angle(frame):
    # 邊緣偵測
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 100, 200, apertureSize=3)

    # 直線偵測
    lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi/180,
        threshold=80,
        minLineLength=80,
        maxLineGap=3
    )

    #edges_frame = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)

    angles = []
    if lines is not None:
        for x1, y1, x2, y2 in lines[:, 0]:
            #cv2.line(edges_frame, (x1, y1), (x2, y2), (0, 0, 255), 1)
            # 由於影像座標系統的y軸是向下，所以計算角度時y軸需要反向，angle 為 -180 ~ 180
            angle = np.degrees(np.arctan2(-(y2 - y1), x2 - x1))
            # 線段的角度在轉180度後是一樣的，因此將角度對應到 -90 ~ 90
            if angle < -90:
                angle += 180
            elif angle > 90:
                angle -= 180
            angles.append(angle)
    #cv2.imwrite("tmp.jpg", edges_frame)

    if len(angles) == 0:
        return None

    # 找出主要的角度
    hist, bins = np.histogram(angles, bins=181, range=(-90.5, 90.5))  # -90.5, -89.5, ..., 89.5, 90.5
    major_angle = int(bins[np.argmax(hist)] + 0.5)  # 對應到 -90 ~ 90 的角度

    return major_angle