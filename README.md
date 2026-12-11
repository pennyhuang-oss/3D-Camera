# Tarsier 3D 相機 → AI 空間應用 POC

注意事項與限制整理在 [NOTES.md](NOTES.md)。

測試 Visinse Tarsier（VR180 立體相機）拍的照片能不能拿來做：量尺寸、深度輔助的 AI 改裝潢、預售屋展示。

## 成品長什麼樣
互動示意（合成場景，非實拍）：https://claude.ai/artifact/D6KVm3TdgDXVLWwW1Pe2Ug

## 照片
用「照片格式」（左右並排，3840×1080，每眼 1920×1080）。樣本放在
https://github.com/vincentchiu-insightsoftware/3D-Camera/tree/main/Photos

## 安裝
```
pip install -r requirements.txt
```

## 流程
```
# 1. 拆左右眼
python scripts/split_eyes.py Photos out/eyes

# 2. 算深度（每張輸出 _depth.jpg 熱圖、_disp.npy 視差、_meta.json 檢查數據）
python scripts/stereo_depth.py Photos out/depth

# 3. 量兩點距離（座標從左眼照片讀）
python scripts/measure.py out/depth/photoXXX_disp.npy 850 620 1010 620

# 3a. 先用已知長度校正一次，例如門框寬 0.90 m
python scripts/measure.py out/depth/photoXXX_disp.npy 850 620 1010 620 --known 0.90
#    之後量測帶上印出來的 --scale
```

## 第一批照片（辦公室 13 張）的結果
- 左右眼垂直偏移穩定在約 2 px：出廠校正可用，不用自己標定。
- 近景（1～6 m）深度可用，遠景（>8 m）視差只剩幾個像素，深度粗糙。
- 後半的照片較糊（手持、光線不足），量測用的照片請上腳架。
- 天花板燈、窗戶過曝處算不出深度。

## 已知限制
- 目前用傳統 SGBM，白牆等無紋理區域會有破洞；換 AI 立體模型（FoundationStereo、RAFT-Stereo）可改善，需要 GPU。
- 焦距與基線是估計值（--fov、--baseline），公尺數要經 `--known` 校正後才可信。
- 這是 POC，還沒接 AI 修圖流程。

## 實拍版展示網頁
用 3 張左眼照片各產 3 種風格（GPT Image，透過 Higgsfield），加上視差圖做成可切換、可對照、可量測的頁面：
https://claude.ai/artifact/7ARSiyQ5o51fWUZxeUwP1S

```
python scripts/build_preview.py <工作資料夾> out/preview.html
```
工作資料夾需有 `<room>.jpg`、`gen/<room>_<style>.png`、`depth/*_disp.npy`，對應表在 `scripts/build_preview.py` 開頭。

## 連續空間版（13 張全放進同一個 3D 空間）
每張照片用視差做成深度浮雕，依 `scripts/build_walk.py` 裡猜的平面配置擺進 Three.js 場景，可走動、環顧、俯視。
房間位置與每張照片的座標、朝向都在該檔案開頭，可直接改。
```
python scripts/build_walk.py <工作資料夾> out/walk.html
```

## 3D 示意模型版（推薦給客戶看的形態）
依 13 張實拍照片手動建模（格局、家具、材質為估計），可走動、俯視、切換風格；在每個拍攝點按「對照實拍」可把照片疊在模型上比對。
```
python scripts/crop_textures.py <工作資料夾>      # 先從照片裁材質
python scripts/build_model.py <工作資料夾> out/model.html
```
家具位置在 `scripts/model_template.html` 的 furniture 區塊，房間與拍攝點在 `scripts/build_walk.py`。

## 影片 → 3D 重建
### 在有 NVIDIA 顯卡的 Windows 電腦上（已驗證：COLMAP GPU 版 + Brush，免費、可商用、輸出 .ply）
工具（都是免費開源的預編譯版，解壓即用，放在 `C:\Users\<你>\tools`）：
- COLMAP 4.2.1 CUDA：https://github.com/colmap/colmap/releases （`colmap-x64-windows-cuda.zip`），loop detection 用的字典樹 https://github.com/colmap/colmap/releases/download/3.11.1/vocab_tree_faiss_flickr100K_words32K.bin
- Brush 0.3.0：https://github.com/ArthurBrussee/brush/releases （`brush-app-x86_64-pc-windows-msvc.zip`）
```
pip install -r requirements.txt pycolmap
python scripts/video_to_frames.py 影片.mp4 work\frames --fps 3 --width 6144          # 全解析度，每眼 3072×3072
python scripts/vr180_to_pinhole.py work\frames work\pin --eye both --yaws=-55,0,55 --hfov 90 --size 1536x1152
python scripts/colmap_gpu.py work\pin work\colmap --colmap <tools>\colmap\bin\colmap.exe --vocab <tools>\colmap\vocab_tree_faiss_flickr100K_words32K.bin
python scripts/scale_model.py work\colmap\sparse\0 work\scene\sparse\0 --baseline 0.065   # 左右眼基線 → 公尺
mklink /J work\scene\images work\pin
<tools>\brush\brush_app.exe work\scene --total-steps 30000 --export-every 30000 --export-path work --export-name boss.ply
```
老闆辦公室第二支影片（114 秒、兩眼都乾淨）的實測：343 幀 × 2 眼 × 3 朝向 = 2058 張，RTX 4070 Ti SUPER 上特徵擷取 75 秒、匹配 10 分鐘、全域建圖約 25 分鐘（束調整在 CPU），
定位 2055/2058 張、重投影誤差 1.14 px；Brush 訓練 30k 步約 13 分鐘，輸出 340 MB 的 .ply。看結果用 SuperSplat（https://playcanvas.com/supersplat/editor）開 .ply。成品：https://github.com/vincentchiu-insightsoftware/3D-Camera/releases/download/boss-office-video/boss_office_gaussian_splat_2026-10-01.ply

**Postshot 的授權**：Free 版可以把影片做成場景、在裡面走動看，但**不能匯出 .ply**（Indie 付費功能）、命令列是 Studio 付費功能、且限非商業用途。要 .ply 走上面的 COLMAP + Brush。
把 `work\scene`（含 `sparse\0` 與 `images`）拖進 Postshot 也能直接訓練（會跳過它自己的定位）。

### 網頁版檢視器（Claude Artifact）
老闆辦公室成品：https://claude.ai/artifact/A4mp9d5wS8E11RbV38SAaF （私人連結，要給別人看請在頁面 Share 設定）
```
pip install plyfile
python scripts/ply_to_splat.py work\boss.ply work\viewer        # .ply → .splat（48 MB）→ 14 MB 一塊
copy scripts\splat_viewer.html work\viewer\index.html           # 改 CHUNKS、VIEWS（預設視角）
```
然後用 Claude Code 的 Artifact 工具把 `index.html` 連同 `boss.*.wasm`、`boss.*.js` 一起發布（一次最多 64 MB，分兩次）。網頁先用 fetch 抓 .wasm，被擋（Claude 桌面 App）就改用 script 載入 .js。GitHub Release 的檔案沒有 CORS 標頭，網頁檢視器不能直接抓，所以資料要跟網頁放在一起。

### 沒有 GPU（CPU 版，出點雲）
```
python scripts/video_to_frames.py 影片.mp4 work/frames --fps 3
python scripts/vr180_to_pinhole.py work/frames work/pin --yaws=-55,0,55 --hfov 90 --size 1024x768
python scripts/colmap_poses.py work/pin work/colmap            # 需要 pip install pycolmap，約 15 分鐘
python scripts/fuse_depth.py work/pin work/colmap/sparse/0 work/cloud.ply   # 需要 pip install open3d
python scripts/build_cloud_page.py work/cloud.ply work/site    # 產生 index.html + cloud.bin
```
拍攝要點：右眼不能被手擋到（第一支影片右眼全程被擋，只能用左眼；第二支重拍後兩眼可用，才有辦法用基線定公尺尺度）；慢走、繞牆、走道也要拍、燈全開。
