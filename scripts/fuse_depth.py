#!/usr/bin/env python3
"""用 COLMAP 的相機位置，對相鄰幀做立體匹配算深度，融合成一份彩色點雲（CPU 可跑）。

用法: python scripts/fuse_depth.py <透視圖資料夾> <colmap/sparse/0> <輸出 ply> [--max-points 1200000] [--step 2]
原理：影片裡相鄰兩幀的相機位置不同，等於一組「隨時間形成的立體相機」。對每一幀挑一個基線合適的鄰居，
      做極線校正 → SGBM 視差 → 反投影成 3D 點，全部累積後去雜訊、體素降採樣。
尺度：COLMAP 的單位是任意的；這裡假設相機離地約 1.45 m（手持胸口高度），用地板平面把整體縮放成公尺。
"""
import sys, argparse, pathlib, math
import numpy as np, cv2, pycolmap, open3d as o3d

def pose_of(img):
    """回傳 world→cam 的 R, t 與相機中心 C。"""
    T = img.cam_from_world().matrix() if callable(getattr(img, 'cam_from_world', None)) else img.cam_from_world.matrix()
    R, t = T[:3, :3], T[:3, 3]
    return R, t, -R.T @ t

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('images'); ap.add_argument('sparse'); ap.add_argument('out')
    ap.add_argument('--max-points', type=int, default=1200000); ap.add_argument('--step', type=int, default=2)
    ap.add_argument('--cam-height', type=float, default=1.45)
    a = ap.parse_args()
    rec = pycolmap.Reconstruction(a.sparse)
    cam = next(iter(rec.cameras.values()))
    fx, fy, cx, cy = cam.params[:4] if len(cam.params) >= 4 else (cam.params[0], cam.params[0], cam.params[1], cam.params[2])
    K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], float)
    imgs = sorted(rec.images.values(), key=lambda im: im.name)
    # 依朝向分組（同朝向的相鄰幀才適合做立體配對）
    groups = {}
    for im in imgs:
        key = im.name.split('_y')[-1].split('.')[0]
        groups.setdefault(key, []).append(im)
    # 場景尺度參考：稀疏點到相機的中位距離
    pts3 = np.array([p.xyz for p in rec.points3D.values()])
    centers = np.array([pose_of(im)[2] for im in imgs])
    med_depth = float(np.median(np.linalg.norm(pts3[:, None, :] - centers[None, ::10, :], axis=2).min(1)))
    print(f'已定位 {len(imgs)} 張，稀疏點 {len(pts3)}，場景中位距離(任意單位) {med_depth:.3f}')
    all_xyz, all_rgb = [], []
    sg = cv2.StereoSGBM_create(minDisparity=0, numDisparities=128, blockSize=5, P1=8 * 3 * 25, P2=32 * 3 * 25,
                               uniquenessRatio=10, speckleWindowSize=200, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_HH)
    done = 0
    for key, seq in groups.items():
        for i in range(0, len(seq), a.step):
            im = seq[i]; R1, t1, C1 = pose_of(im)
            # 挑鄰居：基線約場景距離 1.5%～6%、旋轉小於 10°、且移動方向與視線夾角大（橫向基線才能做立體匹配）
            best = None; x1 = R1.T @ np.array([1.0, 0, 0])
            for j in range(i + 1, min(i + 10, len(seq))):
                R2_, t2_, C2 = pose_of(seq[j]); bvec = C2 - C1; b = np.linalg.norm(bvec) / med_depth
                if b < 0.015: continue
                if b > 0.06: break
                rot = math.degrees(math.acos(min(1, max(-1, (np.trace(R2_ @ R1.T) - 1) / 2))))
                if rot > 12: break
                if abs(np.dot(bvec / np.linalg.norm(bvec), x1)) > 0.7: best = seq[j]; break
            if best is None: continue
            R2, t2, C2 = pose_of(best)
            R = R2 @ R1.T; t = t2 - R @ t1     # cam1 → cam2
            I1 = cv2.imread(str(pathlib.Path(a.images) / im.name)); I2 = cv2.imread(str(pathlib.Path(a.images) / best.name))
            if I1 is None or I2 is None: continue
            h, w = I1.shape[:2]
            D = np.zeros(5); R1r, R2r, P1, P2, Q, _, _ = cv2.stereoRectify(K, D, K, D, (w, h), R, t.reshape(3, 1), alpha=0)
            m1x, m1y = cv2.initUndistortRectifyMap(K, D, R1r, P1, (w, h), cv2.CV_32FC1)
            m2x, m2y = cv2.initUndistortRectifyMap(K, D, R2r, P2, (w, h), cv2.CV_32FC1)
            r1 = cv2.remap(I1, m1x, m1y, cv2.INTER_LINEAR); r2 = cv2.remap(I2, m2x, m2y, cv2.INTER_LINEAR)
            g1, g2 = cv2.cvtColor(r1, cv2.COLOR_BGR2GRAY), cv2.cvtColor(r2, cv2.COLOR_BGR2GRAY)
            disp = sg.compute(g1, g2).astype(np.float32) / 16.0
            # 左右一致性檢查：反向再算一次
            sg2 = cv2.StereoSGBM_create(minDisparity=-128, numDisparities=128, blockSize=5, P1=8 * 3 * 25, P2=32 * 3 * 25, uniquenessRatio=10, speckleWindowSize=200, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_HH)
            dispR = -sg2.compute(g2, g1).astype(np.float32) / 16.0
            ys, xs = np.mgrid[0:h, 0:w]
            xr = np.clip((xs - disp).astype(int), 0, w - 1)
            ok = (disp > 1.0) & (np.abs(disp - dispR[ys, xr]) < 1.5) & (g1 > 8)
            ok[:, :40] = False; ok[:, -40:] = False
            pts = cv2.reprojectImageTo3D(disp, Q)[ok]                 # rectified cam1 座標
            col = r1[ok][:, ::-1]
            keep = np.isfinite(pts).all(1) & (pts[:, 2] > 0) & (pts[:, 2] < med_depth * 4)
            pts, col = pts[keep], col[keep]
            # 回到世界座標：rectified cam1 → cam1 → world
            pw = (R1.T @ (R1r.T @ pts.T - t1[:, None])).T
            if len(pw) > 60000:
                sel = np.random.choice(len(pw), 60000, replace=False); pw, col = pw[sel], col[sel]
            all_xyz.append(pw); all_rgb.append(col); done += 1
            if done % 20 == 0: print(f'  已處理 {done} 組，累積 {sum(len(x) for x in all_xyz)} 點', flush=True)
    xyz = np.concatenate(all_xyz); rgb = np.concatenate(all_rgb)
    print(f'原始點數 {len(xyz)}')
    pc = o3d.geometry.PointCloud(); pc.points = o3d.utility.Vector3dVector(xyz); pc.colors = o3d.utility.Vector3dVector(rgb / 255.0)
    pc = pc.voxel_down_sample(med_depth * 0.004)
    pc, _ = pc.remove_statistical_outlier(nb_neighbors=24, std_ratio=1.6)
    # 尺度與方向：用 RANSAC 找地板平面（相機下方最大的平面），把法線轉成 +Y、相機高度定為 cam_height 公尺
    plane, inl = pc.segment_plane(distance_threshold=med_depth * 0.01, ransac_n=3, num_iterations=2000)
    n = np.array(plane[:3]); d = plane[3]
    cam_mean = centers.mean(0)
    if np.dot(n, cam_mean) + d < 0: n, d = -n, -d          # 讓法線指向相機那一側
    dist_cam = np.dot(n, cam_mean) + d
    scale = a.cam_height / dist_cam
    up = n; z_axis = np.cross(up, [1, 0, 0]); z_axis /= np.linalg.norm(z_axis); x_axis = np.cross(z_axis, up)
    Rw = np.stack([x_axis, up, z_axis])                 # world→(x, up, z)
    P = (Rw @ (np.asarray(pc.points)).T).T * scale
    floor_y = (Rw @ (-d * n)).dot([0, 1, 0]) * scale
    P[:, 1] -= floor_y
    pc.points = o3d.utility.Vector3dVector(P)
    cams = (Rw @ centers.T).T * scale; cams[:, 1] -= floor_y
    if len(pc.points) > a.max_points:
        pc = pc.random_down_sample(a.max_points / len(pc.points))
    o3d.io.write_point_cloud(a.out, pc, write_ascii=False)
    np.save(str(pathlib.Path(a.out).with_suffix('.cams.npy')), cams)
    bb = pc.get_axis_aligned_bounding_box()
    print(f'輸出 {len(pc.points)} 點 → {a.out}；範圍(公尺) {np.round(bb.min_bound,2)} ~ {np.round(bb.max_bound,2)}；尺度依相機離地 {a.cam_height} m 假設')

if __name__ == '__main__':
    main()
