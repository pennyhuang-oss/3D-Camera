#!/usr/bin/env python3
"""從視差圖量兩點之間的實際距離（測試用）。

用法:
  量距離  python scripts/measure.py <xxx_disp.npy> x1 y1 x2 y2 [--fov 100] [--baseline 0.065] [--scale 1.0]
  校正    python scripts/measure.py <xxx_disp.npy> x1 y1 x2 y2 --known 0.90
          --known 給這兩點的實際距離（公尺），程式會算出 --scale，之後量測都帶上這個 scale。

座標是左眼照片上的像素位置 (x 向右, y 向下)，可以用任何看圖軟體讀出來。
"""
import sys, argparse, math
import numpy as np

def point3d(d, x, y, focal, baseline, win=7):
    """取該點附近的視差中位數，避免剛好點到黑洞。"""
    h, w = d.shape
    x0, x1 = max(0, x - win), min(w, x + win + 1); y0, y1 = max(0, y - win), min(h, y + win + 1)
    patch = d[y0:y1, x0:x1]; patch = patch[patch > 0]
    if patch.size == 0:
        sys.exit(f"({x},{y}) 附近沒有有效視差，換一個有紋理的點")
    disp = float(np.median(patch))
    Z = focal * baseline / disp
    return np.array([(x - w / 2) * Z / focal, (y - h / 2) * Z / focal, Z]), disp

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("disp"); ap.add_argument("x1", type=int); ap.add_argument("y1", type=int)
    ap.add_argument("x2", type=int); ap.add_argument("y2", type=int)
    ap.add_argument("--fov", type=float, default=100.0); ap.add_argument("--baseline", type=float, default=0.065)
    ap.add_argument("--scale", type=float, default=1.0, help="校正係數（由 --known 求得）")
    ap.add_argument("--known", type=float, help="這兩點的實際距離（公尺），用來校正")
    a = ap.parse_args()
    d = np.load(a.disp); h, w = d.shape
    focal = (w / 2) / math.tan(math.radians(a.fov) / 2)
    P1, d1 = point3d(d, a.x1, a.y1, focal, a.baseline)
    P2, d2 = point3d(d, a.x2, a.y2, focal, a.baseline)
    dist = float(np.linalg.norm(P1 - P2)) * a.scale
    print(f"點1 視差 {d1:.1f} px, 深度 {P1[2]*a.scale:.2f} m")
    print(f"點2 視差 {d2:.1f} px, 深度 {P2[2]*a.scale:.2f} m")
    print(f"兩點距離: {dist:.3f} m")
    if a.known:
        s = a.known / (dist / a.scale)
        print(f"校正係數 --scale {s:.4f}（實際 {a.known} m）；之後量測請帶 --scale {s:.4f}")
