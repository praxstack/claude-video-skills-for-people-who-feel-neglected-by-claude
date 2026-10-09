import sys, numpy as np
from PIL import Image
import cv2
from rapidocr_onnxruntime import RapidOCR


def lum(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


img = np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(np.float64)
L = lum(img)
res, _ = RapidOCR()(sys.argv[1])
for box, txt, conf in res or []:
    b = np.array(box); x0, y0 = np.floor(b.min(0)).astype(int); x1, y1 = np.ceil(b.max(0)).astype(int)
    pad = 3; x0, y0 = max(0, x0 - pad), max(0, y0 - pad); x1, y1 = x1 + pad, y1 + pad
    P = L[y0:y1, x0:x1]
    lo, hi = np.percentile(P, 5), np.percentile(P, 99)
    mid = (lo + hi) / 2
    ink = P > mid if (P > mid).mean() < 0.5 else P < mid
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    hs = [int(h) for h in st[1:, cv2.CC_STAT_HEIGHT] if h >= 3]
    cap = np.percentile(hs, 80) if hs else 0
    print(f"{cap / 0.727:5.1f} {(hi + .05) / (lo + .05):5.2f} {txt}")
