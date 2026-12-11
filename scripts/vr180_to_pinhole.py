#!/usr/bin/env python3
"""把 Tarsier VR 格式（左右並排、每眼 180°×180° 等距柱狀投影）展開成一般透視圖，給 COLMAP 用。

用法: python scripts/vr180_to_pinhole.py <幀資料夾> <輸出資料夾> [--eye left|right|both] [--yaws -55,0,55] [--hfov 90] [--size 1024x768]
每一幀輸出多個朝向的透視圖，檔名 <幀名>_y<朝向>.jpg；--eye both 時左右眼都展開，檔名 <幀名>_L_y<朝向>.jpg / <幀名>_R_y<朝向>.jpg
（同一幀的左右眼與各朝向排序後相鄰，COLMAP sequential matcher 才會互相配對）。並寫出 camera.txt（PINHOLE 內參）。
"""
import sys, argparse, pathlib, math
import cv2, numpy as np

def build_map(W, H, hfov_deg, yaw_deg, src_w, src_h):
    """透視圖每個像素 → 等距柱狀影像上的取樣座標。等距柱狀：x 對應經度 [-90°,90°]，y 對應緯度 [-90°,90°]。"""
    f = (W / 2) / math.tan(math.radians(hfov_deg) / 2)
    xs, ys = np.meshgrid(np.arange(W), np.arange(H))
    dx = (xs - W / 2) / f; dy = (ys - H / 2) / f; dz = np.ones_like(dx)
    yaw = math.radians(yaw_deg); cy, sy = math.cos(yaw), math.sin(yaw)
    x = dx * cy + dz * sy; z = -dx * sy + dz * cy; y = dy
    lon = np.arctan2(x, z); lat = np.arctan2(y, np.sqrt(x * x + z * z))
    mx = ((lon / (math.pi / 2)) * 0.5 + 0.5) * (src_w - 1)
    my = ((lat / (math.pi / 2)) * 0.5 + 0.5) * (src_h - 1)
    return mx.astype(np.float32), my.astype(np.float32), f

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--eye', default='left', choices=['left', 'right', 'both'])
    ap.add_argument('--yaws', default='-55,0,55'); ap.add_argument('--hfov', type=float, default=90)
    ap.add_argument('--size', default='1024x768')
    a = ap.parse_args()
    src, out = pathlib.Path(a.src), pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    W, H = map(int, a.size.split('x')); yaws = [float(y) for y in a.yaws.split(',')]
    eyes = ['left', 'right'] if a.eye == 'both' else [a.eye]
    files = sorted(p for p in src.iterdir() if p.suffix.lower() in ('.jpg', '.png'))
    im0 = cv2.imread(str(files[0])); half = im0.shape[1] // 2; sh = im0.shape[0]
    maps = {y: build_map(W, H, a.hfov, y, half, sh) for y in yaws}
    f = maps[yaws[0]][2]
    n = 0
    for i, p in enumerate(files):
        im = cv2.imread(str(p))
        for eye in eyes:
            img = im[:, :half] if eye == 'left' else im[:, half:]
            tag = '' if a.eye != 'both' else ('_L' if eye == 'left' else '_R')
            for y in yaws:
                mx, my, _ = maps[y]
                view = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
                cv2.imwrite(str(out / f'{p.stem}{tag}_y{int(y):+d}.jpg'), view, [cv2.IMWRITE_JPEG_QUALITY, 93]); n += 1
        if i % 50 == 0: print(f'{i}/{len(files)}', flush=True)
    (out / 'camera.txt').write_text(f'PINHOLE {W} {H} {f:.3f} {f:.3f} {W/2} {H/2}\n')
    print(f'完成 {len(files)} 幀 × {len(eyes)} 眼 × {len(yaws)} 個朝向 = {n} 張，焦距 {f:.1f} px')

if __name__ == '__main__':
    main()
