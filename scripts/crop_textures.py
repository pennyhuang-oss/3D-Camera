#!/usr/bin/env python3
"""從左眼照片裁出材質色票（地板、牆、木紋、櫃子…），做成可重複貼圖，輸出 tex_b64.json 給 build_model.py。

用法: python scripts/crop_textures.py <工作資料夾>
座標是 1920×1080 左眼照片上的像素範圍；換一批照片時改下方 CROPS。
"""
import sys, json, base64, pathlib
import cv2, numpy as np

# name: (檔名片段, x0, y0, x1, y1, 輸出尺寸, 是否鏡像拼接成無縫)
CROPS = {
    'floor':     ('52_03_', 700, 780, 1150, 1080, 512, True),
    'wall':      ('51_54_', 30, 80, 300, 900, 256, True),
    'greywall':  ('52_03_', 20, 60, 380, 600, 256, True),
    'wood':      ('52_30_', 950, 100, 1350, 700, 512, True),
    'cabinet':   ('50_37_', 1480, 380, 1900, 560, 256, False),
    'greycab':   ('50_55_', 1380, 560, 1800, 700, 256, False),
    'cardboard': ('50_37_', 640, 400, 1000, 560, 256, False),
    'sofa':      ('51_54_', 1250, 760, 1550, 880, 256, True),
    'rug':       ('51_54_', 700, 850, 1100, 1000, 256, True),
    'chair':     ('47_03_', 1180, 560, 1330, 680, 256, True),
    'door':      ('52_03_', 700, 200, 900, 650, 256, False),
    'blind':     ('47_03_', 1150, 400, 1350, 520, 256, True),
}

def main(work):
    work = pathlib.Path(work); out = {}
    for k, (f, x0, y0, x1, y1, sz, mir) in CROPS.items():
        src = next(work.glob(f'eyes/left/*{f}*.jpg'))
        im = cv2.imread(str(src))[y0:y1, x0:x1]
        if mir:
            im = np.vstack([np.hstack([im, im[:, ::-1]]), np.hstack([im[::-1], im[::-1, ::-1]])])
        im = cv2.resize(im, (sz, sz), interpolation=cv2.INTER_AREA)
        _, j = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 85])
        out[k] = 'data:image/jpeg;base64,' + base64.b64encode(j.tobytes()).decode()
    (work / 'tex_b64.json').write_text(json.dumps(out))
    print(f'寫出 {len(out)} 個材質到 {work / "tex_b64.json"}')

if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
