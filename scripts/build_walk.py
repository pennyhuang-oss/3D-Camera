#!/usr/bin/env python3
"""把所有照片（各自的深度浮雕）擺進一個猜測的平面配置，組成可走動、可旋轉的連續空間頁面。

用法: python scripts/build_walk.py <工作資料夾> <輸出 html>
工作資料夾需有:
  eyes/left/<原檔名>.jpg      左眼照片 (split_eyes.py)
  depth/<原檔名>_disp.npy      視差 (stereo_depth.py)
  gen/<room>_<style>.png       AI 風格圖（可選，對應表在 VARIANTS）
平面配置（房間、每張照片的位置與朝向）在下方 ROOMS / PHOTOS，是示意用的猜測，可直接改。
座標單位公尺，x 向東（右），z 向南（下）；yaw 0 = 朝北，90 = 朝東。
"""
import sys, json, base64, pathlib
import cv2, numpy as np

ROOMS = [
    # open: 哪幾面牆是開口（N 北 E 東 S 南 W 西），用來讓房間之間走得通
    {'name': '辦公區', 'x': 0, 'z': 0, 'w': 12, 'd': 8, 'open': 'S'},
    {'name': '會議室', 'x': 12, 'z': 0, 'w': 5, 'd': 4, 'open': 'W'},
    {'name': '事務機房', 'x': 12, 'z': 4, 'w': 5, 'd': 4, 'open': 'S'},
    {'name': '走道', 'x': 0, 'z': 8, 'w': 17, 'd': 2.5, 'open': 'NS'},
    {'name': '休息室', 'x': 0, 'z': 10.5, 'w': 6, 'd': 4.5, 'open': 'N'},
    {'name': '玄關走廊', 'x': 6, 'z': 10.5, 'w': 6, 'd': 4.5, 'open': 'NE'},
    {'name': '接待區', 'x': 12, 'z': 10.5, 'w': 5, 'd': 4.5, 'open': 'NW'},
]
# (原檔名, 標籤, x, z, yaw)
PHOTOS = [
    ('photo2026_09_30_15_47_03_', '辦公區 A', 2.0, 7.0, 40),
    ('photo2026_09_30_15_50_20_', '辦公區 B', 1.0, 4.0, 70),
    ('photo2026_09_30_15_50_37_', '辦公區 C', 3.0, 5.5, 20),
    ('photo2026_09_30_15_50_55_', '辦公區 D', 6.0, 6.5, 10),
    ('photo2026_09_30_15_51_12_', '辦公區 E', 11.0, 6.0, 300),
    ('photo2026_09_30_15_51_25_', '會議室外', 14.0, 3.5, 0),
    ('photo2026_09_30_15_51_30_', '事務機房', 13.0, 7.3, 30),
    ('photo2026_09_30_15_51_43_', '休息室門口', 4.2, 9.4, 190),
    ('photo2026_09_30_15_51_54_', '休息室', 3.6, 11.0, 195),
    ('photo2026_09_30_15_52_03_', '走廊 A', 6.6, 12.5, 90),
    ('photo2026_09_30_15_52_17_', '走廊 B', 8.5, 12.0, 60),
    ('photo2026_09_30_15_52_22_', '玻璃隔間', 9.5, 11.5, 20),
    ('photo2026_09_30_15_52_30_', '接待區', 13.2, 12.6, 100),
]
STYLES = {'orig': '原始', 'nordic': '北歐', 'japandi': '日式', 'modern': '現代'}
VARIANTS = {'photo2026_09_30_15_50_55_': 'office', 'photo2026_09_30_15_52_03_': 'hall', 'photo2026_09_30_15_51_43_': 'lounge'}

def b64jpg(path, w=1280, q=80):
    im = cv2.imread(str(path)); h = int(im.shape[0] * w / im.shape[1])
    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    _, j = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])
    return 'data:image/jpeg;base64,' + base64.b64encode(j.tobytes()).decode()

def b64disp(npy):
    d = np.load(str(npy)); valid = (d > 0).astype(np.uint8)
    filled = cv2.inpaint((np.clip(d, 0, 127) * 2).astype(np.uint8), 1 - valid, 5, cv2.INPAINT_TELEA)
    filled = cv2.medianBlur(filled, 5)
    small = cv2.resize(filled, (480, 270), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (7, 7), 0)
    _, png = cv2.imencode('.png', small)
    return 'data:image/png;base64,' + base64.b64encode(png.tobytes()).decode()

def main(work, out_html):
    work = pathlib.Path(work); photos = []
    for stem, label, x, z, yaw in PHOTOS:
        p = {'id': stem, 'label': label, 'x': x, 'z': z, 'yaw': yaw,
             'img': {'orig': b64jpg(work / 'eyes' / 'left' / f'{stem}.jpg')},
             'disp': b64disp(work / 'depth' / f'{stem}_disp.npy')}
        if stem in VARIANTS:
            for s in STYLES:
                if s != 'orig':
                    f = work / 'gen' / f'{VARIANTS[stem]}_{s}.png'
                    if f.exists(): p['img'][s] = b64jpg(f)
        photos.append(p); print(label, 'variants:', list(p['img']))
    data = json.dumps({'rooms': ROOMS, 'photos': photos, 'styles': STYLES, 'eye': 1.45}, ensure_ascii=False)
    tpl = (pathlib.Path(__file__).parent / 'walk_template.html').read_text(encoding='utf-8')
    pathlib.Path(out_html).write_text(tpl.replace('/*__DATA__*/null', data), encoding='utf-8')
    print(f'寫出 {out_html}，{(len(tpl) + len(data)) / 1e6:.1f} MB')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
