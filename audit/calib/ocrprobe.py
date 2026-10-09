import sys, numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR
def lum(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]
def cr(a, b):
    hi, lo = max(a, b), min(a, b); return (hi + 0.05) / (lo + 0.05)
img = np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(np.float64)
eng = RapidOCR()
res, _ = eng(sys.argv[1])
for box, txt, conf in res or []:
    b = np.array(box); x0, y0 = b.min(0); x1, y1 = b.max(0)
    h = np.linalg.norm(b[3] - b[0]); 
    patch = img[int(y0):int(y1)+1, int(x0):int(x1)+1].reshape(-1, 3)
    L = lum(patch)
    lo, hi = np.percentile(L, 5), np.percentile(L, 99)
    print(f"{h:6.1f} {cr(lo,hi):5.2f} {float(conf):.2f} {txt}")
