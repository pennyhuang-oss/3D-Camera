#!/usr/bin/env python3
"""把 fuse_depth.py 的點雲（.ply）打包成網頁：cloud.bin（二進位點資料）+ index.html（檢視器）。

用法: python scripts/build_cloud_page.py <點雲.ply> <輸出資料夾>
cloud.bin 格式：uint32 點數 N，接著 N×3 個 int16（xyz，公釐），接著 N×3 個 uint8（rgb）。
"""
import sys, json, pathlib
import numpy as np, open3d as o3d

def main(ply, out):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    pc = o3d.io.read_point_cloud(ply)
    P = np.asarray(pc.points); C = (np.asarray(pc.colors) * 255).astype(np.uint8)
    keep = (np.abs(P) < 32).all(1); P, C = P[keep], C[keep]
    n = len(P)
    with open(out / 'cloud.bin', 'wb') as f:
        f.write(np.uint32(n).tobytes()); f.write(np.round(P * 1000).astype(np.int16).tobytes()); f.write(C.tobytes())
    cams_file = pathlib.Path(ply).with_suffix('.cams.npy')
    cams = np.load(cams_file).round(3).tolist() if cams_file.exists() else []
    meta = json.dumps({'file': 'cloud.bin', 'cams': cams, 'n': int(n)})
    tpl = (pathlib.Path(__file__).parent / 'cloud_template.html').read_text(encoding='utf-8')
    (out / 'index.html').write_text(tpl.replace('/*__META__*/null', meta), encoding='utf-8')
    print(f'{n} 點，cloud.bin {(out / "cloud.bin").stat().st_size / 1e6:.1f} MB → {out}')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
