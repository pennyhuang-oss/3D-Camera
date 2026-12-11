#!/usr/bin/env python3
"""用左右眼視差算深度（測試用，傳統 SGBM 演算法，不需要 GPU）。

用法: python scripts/stereo_depth.py <照片資料夾> <輸出資料夾> [--fov 100] [--baseline 0.065]

每張照片輸出:
  <名稱>_depth.jpg   上半原圖、下半深度熱圖（紅近藍遠，黑=算不出）
  <名稱>_disp.npy    視差矩陣 (px)，給 measure.py 用
  <名稱>_meta.json   對齊檢查、覆蓋率、估算的焦距與基線
--fov 與 --baseline 是估計值，量出的公尺數只在校正後才準（見 measure.py）。
"""
import sys, json, pathlib, argparse, math
import cv2, numpy as np

def alignment_check(gL, gR):
    """用特徵點看左右眼有沒有垂直錯位；理想是接近 0 且穩定。"""
    sift = cv2.SIFT_create(3000)
    kL, dL = sift.detectAndCompute(gL, None)
    kR, dR = sift.detectAndCompute(gR, None)
    if dL is None or dR is None:
        return {"matches": 0}
    good = [a for a, b in cv2.BFMatcher().knnMatch(dL, dR, k=2) if a.distance < 0.7 * b.distance]
    if len(good) < 20:
        return {"matches": len(good)}
    pL = np.float32([kL[a.queryIdx].pt for a in good]); pR = np.float32([kR[a.trainIdx].pt for a in good])
    _, mask = cv2.findFundamentalMat(pL, pR, cv2.FM_RANSAC, 1.0, 0.99)
    inl = mask.ravel() == 1
    dy = pR[inl, 1] - pL[inl, 1]; dx = pL[inl, 0] - pR[inl, 0]
    return {"matches": int(inl.sum()), "vertical_offset_px": round(float(np.median(dy)), 2),
            "vertical_std_px": round(float(dy.std()), 2),
            "disparity_p5_p95_px": [round(float(np.percentile(dx, 5)), 1), round(float(np.percentile(dx, 95)), 1)]}

def compute_disparity(gL, gR, num=192):
    sg = cv2.StereoSGBM_create(minDisparity=0, numDisparities=num, blockSize=5,
                               P1=8 * 3 * 25, P2=32 * 3 * 25, uniquenessRatio=8,
                               speckleWindowSize=150, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_HH)
    return sg.compute(gL, gR).astype(np.float32) / 16.0

def colorize(d):
    valid = d > 0
    out = np.zeros(d.shape, np.uint8)
    if valid.any():
        lo, hi = np.percentile(d[valid], [2, 98])
        out[valid] = (np.clip((d[valid] - lo) / max(hi - lo, 1e-6), 0, 1) * 255).astype(np.uint8)
    col = cv2.applyColorMap(out, cv2.COLORMAP_TURBO)
    col[~valid] = 0
    return col

def process(path, out, fov_deg, baseline):
    im = cv2.imread(str(path)); h, w = im.shape[:2]; half = w // 2
    L, R = im[:, :half], im[:, half:]
    gL, gR = cv2.cvtColor(L, cv2.COLOR_BGR2GRAY), cv2.cvtColor(R, cv2.COLOR_BGR2GRAY)
    d = compute_disparity(gL, gR)
    valid = d > 0
    focal_px = (half / 2) / math.tan(math.radians(fov_deg) / 2)   # 由水平視角估焦距
    meta = {"file": path.name, "eye_size": [half, h], "sharpness": round(float(cv2.Laplacian(gL, cv2.CV_64F).var()), 1),
            "alignment": alignment_check(gL, gR), "valid_coverage": round(float(valid.mean()), 3),
            "focal_px_est": round(focal_px, 1), "baseline_m": baseline, "fov_deg": fov_deg}
    if valid.any():
        z = focal_px * baseline / d[valid]
        meta["depth_m_p5_p50_p95_est"] = [round(float(v), 2) for v in np.percentile(z, [5, 50, 95])]
    stem = path.stem
    np.save(out / f"{stem}_disp.npy", d)
    cv2.imwrite(str(out / f"{stem}_depth.jpg"), np.vstack([L, colorize(d)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    (out / f"{stem}_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    a = meta["alignment"]
    print(f"{path.name}: 清晰度 {meta['sharpness']:>6.0f} | 垂直偏移 {a.get('vertical_offset_px','?')} px | 覆蓋率 {meta['valid_coverage']:.0%}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--fov", type=float, default=100.0, help="每眼水平視角估計值（度）")
    ap.add_argument("--baseline", type=float, default=0.065, help="兩鏡頭間距估計值（公尺）")
    a = ap.parse_args()
    src, out = pathlib.Path(a.src), pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for p in sorted(x for x in src.iterdir() if x.suffix.lower() in (".jpg", ".jpeg", ".png")):
        process(p, out, a.fov, a.baseline)
