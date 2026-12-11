#!/usr/bin/env python3
"""把重建點雲擺正、縮放成公尺：用相機軌跡定「上方」，用點雲最低處定地板，假設相機離地 cam_height。

用法: python scripts/normalize_cloud.py <in.ply> <out.ply> [--cam-height 1.45] [--radius 8]
需要 <in>.cams.npy（fuse_depth.py 會一起輸出），會同步輸出 <out>.cams.npy。
"""
import sys, argparse, pathlib
import numpy as np, open3d as o3d

def normalize(P, cams, cam_height=1.45, radius=8.0):
    c0 = cams.mean(0)
    # 上方 = 相機軌跡平面的法線（手持高度大致固定），方向取「大多數點在相機下方」
    _, _, vt = np.linalg.svd(cams - c0); up = vt[2]
    if np.median((P - c0) @ up) > 0: up = -up
    x = np.cross(up, [0, 0, 1.0]);
    if np.linalg.norm(x) < 1e-3: x = np.cross(up, [1.0, 0, 0])
    x /= np.linalg.norm(x); z = np.cross(x, up)
    R = np.stack([x, up, z])
    Pr = (P - c0) @ R.T; Cr = (cams - c0) @ R.T
    # 只用相機附近的點找地板，避免遠處飛點
    near = np.linalg.norm(Pr[:, [0, 2]], axis=1) < np.percentile(np.linalg.norm(Cr[:, [0, 2]], axis=1), 95) * 3 + 1e-6
    floor = np.percentile(Pr[near, 1], 2) if near.sum() > 1000 else np.percentile(Pr[:, 1], 2)
    s = cam_height / max(Cr[:, 1].mean() - floor, 1e-6)
    Pr = Pr * s; Cr = Cr * s; Pr[:, 1] -= floor * s; Cr[:, 1] -= floor * s
    keep = (np.linalg.norm(Pr[:, [0, 2]] - Cr[:, [0, 2]].mean(0), axis=1) < radius) & (Pr[:, 1] > -0.3) & (Pr[:, 1] < 4.0)
    return Pr, Cr, keep, s

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--cam-height', type=float, default=1.45); ap.add_argument('--radius', type=float, default=8.0)
    a = ap.parse_args()
    pc = o3d.io.read_point_cloud(a.src); P = np.asarray(pc.points); C = np.asarray(pc.colors)
    cams = np.load(str(pathlib.Path(a.src).with_suffix('.cams.npy')))
    Pr, Cr, keep, s = normalize(P, cams, a.cam_height, a.radius)
    out = o3d.geometry.PointCloud(); out.points = o3d.utility.Vector3dVector(Pr[keep]); out.colors = o3d.utility.Vector3dVector(C[keep])
    out, _ = out.remove_statistical_outlier(nb_neighbors=20, std_ratio=2.0)
    o3d.io.write_point_cloud(a.out, out); np.save(str(pathlib.Path(a.out).with_suffix('.cams.npy')), Cr)
    bb = out.get_axis_aligned_bounding_box()
    print(f'{len(out.points)} 點，縮放 {s:.3f}，範圍 {np.round(bb.min_bound,2)} ~ {np.round(bb.max_bound,2)}，相機高度 {Cr[:,1].mean():.2f} m')

if __name__ == '__main__':
    main()
