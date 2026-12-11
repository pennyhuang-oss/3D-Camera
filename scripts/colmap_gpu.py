#!/usr/bin/env python3
"""用 COLMAP（GPU 版執行檔）從透視圖序列求相機位置與稀疏點雲，輸出 Brush / Postshot 可直接讀的資料夾。

用法: python scripts/colmap_gpu.py <透視圖資料夾> <輸出資料夾> [--colmap colmap.exe] [--overlap 36] [--vocab vocab_tree.bin] [--mapper global|incremental]
透視圖資料夾需有 vr180_to_pinhole.py 寫出的 camera.txt。輸出：
  <輸出資料夾>/database.db、<輸出資料夾>/sparse/0/{cameras,images,points3D}.bin、<輸出資料夾>/images（指向透視圖資料夾的 junction）
--overlap：sequential matcher 往前後各配對幾張。--eye both 且 3 個朝向時每幀 6 張，36 = 前後各 6 幀（3 fps 約 2 秒）。
--vocab：給了就開 loop detection（走回同一處時把前後段接起來，減少漂移）。
--mapper global 用 COLMAP 4.x 的 global_mapper（快很多）；失敗或碎成多段再改 incremental。
"""
import sys, argparse, pathlib, subprocess, time, os, shutil

def run(cmd, log):
    print('$', ' '.join(f'"{c}"' if ' ' in c else c for c in cmd), flush=True)
    t0 = time.time()
    with open(log, 'a', encoding='utf-8') as f:
        r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)
    print(f'  → exit {r.returncode}，{time.time()-t0:.0f}s', flush=True)
    if r.returncode != 0:
        print(open(log, encoding='utf-8', errors='replace').read()[-3000:]); sys.exit(r.returncode)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('images'); ap.add_argument('out')
    ap.add_argument('--colmap', default=os.environ.get('COLMAP_EXE', 'colmap'))
    ap.add_argument('--overlap', type=int, default=36); ap.add_argument('--vocab', default='')
    ap.add_argument('--mapper', default='global', choices=['global', 'incremental'])
    ap.add_argument('--max-features', type=int, default=8192)
    ap.add_argument('--skip-features', action='store_true', help='database.db 已有特徵與匹配時直接跳到建圖')
    a = ap.parse_args()
    images, out = pathlib.Path(a.images).resolve(), pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    db, log = out / 'database.db', out / 'colmap.log'
    model, W, H, fx, fy, cx, cy = (images / 'camera.txt').read_text().split()
    t0 = time.time()
    if not a.skip_features:
        if db.exists(): db.unlink()
        run([a.colmap, 'feature_extractor', '--database_path', str(db), '--image_path', str(images),
             '--ImageReader.camera_model', model, '--ImageReader.single_camera', '1',
             '--ImageReader.camera_params', f'{fx},{fy},{cx},{cy}',
             '--FeatureExtraction.use_gpu', '1', '--SiftExtraction.max_num_features', str(a.max_features)], log)
        print(f'特徵擷取完成 {time.time()-t0:.0f}s', flush=True)
        cmd = [a.colmap, 'sequential_matcher', '--database_path', str(db), '--FeatureMatching.use_gpu', '1',
               '--SequentialMatching.overlap', str(a.overlap), '--SequentialMatching.quadratic_overlap', '1']
        if a.vocab:
            cmd += ['--SequentialMatching.loop_detection', '1', '--SequentialMatching.vocab_tree_path', str(pathlib.Path(a.vocab).resolve()),
                    '--SequentialMatching.loop_detection_period', '6', '--SequentialMatching.loop_detection_num_images', '30']
        run(cmd, log)
        print(f'匹配完成 {time.time()-t0:.0f}s', flush=True)
    sparse = out / 'sparse'
    if sparse.exists(): shutil.rmtree(sparse)
    sparse.mkdir()
    if a.mapper == 'global':
        run([a.colmap, 'global_mapper', '--database_path', str(db), '--image_path', str(images), '--output_path', str(sparse),
             '--GlobalMapper.ba_refine_focal_length', '0', '--GlobalMapper.ba_refine_extra_params', '0'], log)
    else:
        run([a.colmap, 'mapper', '--database_path', str(db), '--image_path', str(images), '--output_path', str(sparse),
             '--Mapper.ba_refine_focal_length', '0', '--Mapper.ba_refine_extra_params', '0'], log)
    print(f'建圖完成 {time.time()-t0:.0f}s', flush=True)
    models = sorted(p for p in sparse.iterdir() if p.is_dir())
    for m in models:
        r = subprocess.run([a.colmap, 'model_analyzer', '--path', str(m)], capture_output=True, text=True, errors='replace')
        info = [l for l in (r.stdout + r.stderr).splitlines() if any(k in l for k in ('Registered', 'Points', 'Observations', 'Mean reprojection', 'Mean track', 'Cameras', 'Frames'))]
        print(f'  model {m.name}: ' + '; '.join(s.strip().split('] ')[-1] for s in info), flush=True)
    # Brush / Postshot 要的 images 資料夾：用 junction 指到透視圖資料夾，不複製
    link = out / 'images'
    if not link.exists():
        subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(images)], capture_output=True)
    print(f'輸出 {sparse}（{len(models)} 個模型），images → {images}')

if __name__ == '__main__':
    main()
