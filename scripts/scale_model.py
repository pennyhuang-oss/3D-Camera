#!/usr/bin/env python3
"""用左右眼的基線把 COLMAP 模型縮放成公尺（右眼乾淨時才有得用）。

用法: python scripts/scale_model.py <sparse/0> <輸出資料夾> [--baseline 0.065]
找每一幀同一朝向的 L/R 影像（vr180_to_pinhole.py --eye both 的命名），量兩相機中心距離，
中位數應該就是相機的實體基線 → 比例 = baseline / 中位數，整個模型（相機位置與 3D 點）乘上比例後另存。
--baseline 是 Tarsier 兩鏡頭的實際間距，目前用 0.065 m 的估計值；要精準請量相機或用已知長度校正。
"""
import sys, argparse, pathlib, re
import numpy as np, pycolmap

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sparse'); ap.add_argument('out'); ap.add_argument('--baseline', type=float, default=0.065)
    a = ap.parse_args()
    rec = pycolmap.Reconstruction(a.sparse)
    imgs = {im.name: im for im in rec.images.values()}
    d = []
    for name, im in imgs.items():
        m = re.match(r'(.*)_L_(y[+-]\d+)\.(jpg|png)$', name)
        if not m: continue
        rn = f'{m.group(1)}_R_{m.group(2)}.{m.group(3)}'
        if rn in imgs:
            d.append(np.linalg.norm(np.asarray(im.projection_center()) - np.asarray(imgs[rn].projection_center())))
    if not d:
        print('找不到成對的 L/R 影像，無法縮放'); sys.exit(1)
    d = np.array(d); med = float(np.median(d)); s = a.baseline / med
    print(f'已定位 {len(imgs)} 張，成對 L/R {len(d)} 組；基線中位數 {med:.5f}（任意單位），'
          f'四分位 {np.percentile(d, 25):.5f}～{np.percentile(d, 75):.5f}，比例 {s:.4f}')
    rec.transform(pycolmap.Sim3d(s, pycolmap.Rotation3d(), np.zeros(3)))
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); rec.write(str(out))
    c = np.array([np.asarray(im.projection_center()) for im in rec.images.values()])
    print(f'已縮放並寫到 {out}；相機軌跡範圍 x {np.ptp(c[:,0]):.2f} m, y {np.ptp(c[:,1]):.2f} m, z {np.ptp(c[:,2]):.2f} m')

if __name__ == '__main__':
    main()
