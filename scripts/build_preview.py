#!/usr/bin/env python3
"""把「原始照片 + AI 改裝潢結果 + 視差圖」組成一個可切換風格、可量距離的展示網頁。

用法: python scripts/build_preview.py <工作資料夾> <輸出 html>
工作資料夾需有:
  <room>.jpg               左眼原始照片
  gen/<room>_<style>.png   AI 產出的各風格圖
  depth/<原檔名>_disp.npy  stereo_depth.py 的視差輸出（用於量測）
房間與風格對應寫在下方 ROOMS / STYLES / DISP_SRC。
"""
import sys, json, base64, pathlib
import cv2, numpy as np

ROOMS = {'hall': '走廊', 'office': '辦公區', 'lounge': '休息室'}
STYLES = {'orig': '原始（拍攝當下）', 'nordic': '北歐', 'japandi': '日式', 'modern': '現代'}
DISP_SRC = {'hall': 'photo2026_09_30_15_52_03_', 'office': 'photo2026_09_30_15_50_55_', 'lounge': 'photo2026_09_30_15_51_43_'}

def b64jpg(path, w=1600, q=82):
    im = cv2.imread(str(path)); h = int(im.shape[0] * w / im.shape[1])
    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    _, j = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])
    return 'data:image/jpeg;base64,' + base64.b64encode(j.tobytes()).decode()

def b64disp(npy):
    """視差 (px) → 補洞 → 縮到 480x270 → 8-bit PNG，像素值 = 視差×2。"""
    d = np.load(str(npy)); valid = (d > 0).astype(np.uint8)
    filled = cv2.inpaint((np.clip(d, 0, 127) * 2).astype(np.uint8), 1 - valid, 5, cv2.INPAINT_TELEA)
    small = cv2.resize(filled, (480, 270), interpolation=cv2.INTER_AREA)
    _, png = cv2.imencode('.png', small)
    return 'data:image/png;base64,' + base64.b64encode(png.tobytes()).decode()

def main(work, out_html):
    work = pathlib.Path(work)
    img, disp = {}, {}
    for r in ROOMS:
        img[r] = {'orig': b64jpg(work / f'{r}.jpg')}
        for s in STYLES:
            if s != 'orig':
                img[r][s] = b64jpg(work / 'gen' / f'{r}_{s}.png')
        disp[r] = b64disp(work / 'depth' / f'{DISP_SRC[r]}_disp.npy')
    data = json.dumps({'rooms': ROOMS, 'styles': STYLES, 'img': img, 'disp': disp}, ensure_ascii=False)
    tpl = (pathlib.Path(__file__).parent / 'preview_template.html').read_text(encoding='utf-8')
    html = tpl.replace('/*__DATA__*/null', data)
    pathlib.Path(out_html).write_text(html, encoding='utf-8')
    print(f'寫出 {out_html}，{len(html) / 1e6:.1f} MB')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
