#!/usr/bin/env python3
"""把 Gaussian Splatting 的 .ply 轉成精簡的 .splat（antimatter15 格式，每個高斯 32 bytes，只留 DC 顏色），並切成小塊給網頁檢視器用。

用法: python scripts/ply_to_splat.py <in.ply> <輸出資料夾> [--chunk-mb 14] [--max-dist 25]
輸出 <資料夾>/boss.splat 與 boss.0.wasm, boss.1.wasm ...（副檔名用 .wasm 是因為 Claude Artifact 只收它認得的二進位類型；內容就是 .splat 的位元組）。
排序：大且不透明的高斯排前面（antimatter15 convert.py 的做法），只載入前幾塊也看得出大樣。
網頁範本在 scripts/splat_viewer.html，改 CHUNKS 與 VIEWS（預設視角，用 COLMAP 相機位置算）即可發布。
"""
import sys, argparse, pathlib
import numpy as np
from plyfile import PlyData

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('ply'); ap.add_argument('out'); ap.add_argument('--chunk-mb', type=float, default=14); ap.add_argument('--max-dist', type=float, default=25)
    ap.add_argument('--name', default='boss')
    a = ap.parse_args()
    v = PlyData.read(a.ply)['vertex'].data
    xyz = np.stack([v['x'], v['y'], v['z']], 1).astype(np.float32)
    sc = np.exp(np.stack([v['scale_0'], v['scale_1'], v['scale_2']], 1).astype(np.float32))
    op = 1 / (1 + np.exp(-v['opacity'].astype(np.float64)))
    rgb = np.clip((np.stack([v['f_dc_0'], v['f_dc_1'], v['f_dc_2']], 1).astype(np.float64) * 0.28209479177387814 + 0.5) * 255, 0, 255)
    rot = np.stack([v['rot_0'], v['rot_1'], v['rot_2'], v['rot_3']], 1).astype(np.float64); rot /= np.linalg.norm(rot, axis=1, keepdims=True)
    alpha = np.round(op * 255)
    dist = np.linalg.norm(xyz - np.median(xyz, 0), axis=1)
    keep = (alpha >= 1) & (dist < a.max_dist) & np.isfinite(xyz).all(1) & np.isfinite(sc).all(1)
    idx = np.where(keep)[0]; order = idx[np.argsort(-(sc[idx].sum(1) * op[idx]))]
    buf = np.zeros(len(order), dtype=[('pos', '<f4', 3), ('scale', '<f4', 3), ('rgba', 'u1', 4), ('rot', 'u1', 4)])
    buf['pos'] = xyz[order]; buf['scale'] = sc[order]
    buf['rgba'][:, :3] = rgb[order].astype(np.uint8); buf['rgba'][:, 3] = alpha[order].astype(np.uint8)
    buf['rot'] = np.clip(rot[order] * 128 + 128, 0, 255).astype(np.uint8)
    raw = buf.tobytes(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / f'{a.name}.splat').write_bytes(raw)
    ch = int(a.chunk_mb * 1e6); ch -= ch % 32
    parts = [raw[i:i + ch] for i in range(0, len(raw), ch)]
    for f in out.glob(f'{a.name}.*.wasm'): f.unlink()
    for i, p in enumerate(parts): (out / f'{a.name}.{i}.wasm').write_bytes(p)
    print(f'{len(v)} → 保留 {len(order)} 個高斯，{len(raw)/1e6:.1f} MB，切成 {len(parts)} 塊：' + ', '.join(f'{len(p)/1e6:.1f}MB' for p in parts))

if __name__ == '__main__':
    main()
