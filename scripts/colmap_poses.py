#!/usr/bin/env python3
"""用 pycolmap（CPU）從透視圖序列求每張相機位置與稀疏點雲。

用法: python scripts/colmap_poses.py <透視圖資料夾> <輸出資料夾> [--overlap 30]
透視圖資料夾需有 vr180_to_pinhole.py 寫出的 camera.txt。輸出 <輸出資料夾>/sparse/0（COLMAP 格式）。
"""
import sys, argparse, pathlib, time
import pycolmap

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('images'); ap.add_argument('out'); ap.add_argument('--overlap', type=int, default=30); ap.add_argument('--refine', action='store_true', help='用 RADIAL 模型並讓 COLMAP 微調焦距與畸變（投影假設不準時用）')
    a = ap.parse_args()
    images, out = pathlib.Path(a.images), pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    db = out / 'database.db'
    if db.exists(): db.unlink()
    model, W, H, fx, fy, cx, cy = (images / 'camera.txt').read_text().split()
    t0 = time.time()
    if a.refine: model, params = 'RADIAL', f'{fx},{cx},{cy},0,0'
    else: params = f'{fx},{fy},{cx},{cy}'
    reader = pycolmap.ImageReaderOptions(camera_model=model, camera_params=params)
    ext = pycolmap.FeatureExtractionOptions(); ext.num_threads = 4; ext.use_gpu = False; ext.sift.max_num_features = 4000
    pycolmap.extract_features(str(db), str(images), camera_mode=pycolmap.CameraMode.SINGLE, reader_options=reader,
                              extraction_options=ext, device=pycolmap.Device.cpu)
    print(f'特徵擷取完成 {time.time()-t0:.0f}s', flush=True)
    pair = pycolmap.SequentialPairingOptions(); pair.overlap = a.overlap; pair.quadratic_overlap = True; pair.loop_detection = False
    mo = pycolmap.FeatureMatchingOptions(); mo.num_threads = 4; mo.use_gpu = False
    pycolmap.match_sequential(str(db), matching_options=mo, pairing_options=pair, device=pycolmap.Device.cpu)
    print(f'匹配完成 {time.time()-t0:.0f}s', flush=True)
    sparse = out / 'sparse'; sparse.mkdir(exist_ok=True)
    opts = pycolmap.IncrementalPipelineOptions(); opts.ba_refine_focal_length = a.refine; opts.ba_refine_extra_params = a.refine
    recs = pycolmap.incremental_mapping(str(db), str(images), str(sparse), options=opts)
    print(f'建圖完成 {time.time()-t0:.0f}s，模型數 {len(recs)}', flush=True)
    for k, r in recs.items():
        print(f'  model {k}: {r.num_reg_images()} 張已定位, {r.num_points3D()} 個 3D 點')
        r.write(str(sparse / str(k)))

if __name__ == '__main__':
    main()
