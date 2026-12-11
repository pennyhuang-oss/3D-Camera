#!/usr/bin/env python3
"""把手動建的 3D 示意模型頁面，配上實拍照片（用於「對照實拍」），輸出成單一 html。

用法: python scripts/build_model.py <工作資料夾> <輸出 html>
工作資料夾需有 eyes/left/<原檔名>.jpg。房間配置與拍攝點位沿用 build_walk.py 的 ROOMS / PHOTOS。
模型裡的家具位置寫在 scripts/model_template.html 的「furniture」區塊。
"""
import sys, json, pathlib
import build_walk as bw

STYLES = {'orig': '原始', 'nordic': '北歐', 'japandi': '日式', 'modern': '現代'}
ACCENT = {'休息室': 'W', '接待區': 'E'}   # 每個房間的重點牆（風格切換時換色）

def main(work, out_html):
    work = pathlib.Path(work)
    rooms = [dict(r, accent=ACCENT.get(r['name'], '')) for r in bw.ROOMS]
    photos = [{'id': stem, 'label': label, 'x': x, 'z': z, 'yaw': yaw, 'img': {'orig': bw.b64jpg(work / 'eyes' / 'left' / f'{stem}.jpg')}}
              for stem, label, x, z, yaw in bw.PHOTOS]
    tex_file = work / 'tex_b64.json'   # 由 crop_textures.py 產生：從照片裁下的材質
    tex = json.loads(tex_file.read_text()) if tex_file.exists() else {}
    data = json.dumps({'rooms': rooms, 'photos': photos, 'styles': STYLES, 'eye': 1.45, 'tex': tex}, ensure_ascii=False)
    tpl = (pathlib.Path(__file__).parent / 'model_template.html').read_text(encoding='utf-8')
    pathlib.Path(out_html).write_text(tpl.replace('/*__DATA__*/null', data), encoding='utf-8')
    print(f'寫出 {out_html}，{(len(tpl) + len(data)) / 1e6:.1f} MB')

if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    main(sys.argv[1], sys.argv[2])
