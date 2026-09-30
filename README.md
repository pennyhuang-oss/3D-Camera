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
### 在有 NVIDIA 顯卡的 Windows 電腦上（推薦，用 Postshot 做 Gaussian Splatting）
```
pip install -r requirements.txt
python scripts/video_to_frames.py 影片.mp4 work\frames --fps 3
python scripts/vr180_to_pinhole.py work\frames work\pin --yaws=-55,0,55 --hfov 90 --size 1536x1152
```
把 `work\pin` 整個資料夾拖進 Postshot（jawset.com）→ Camera 選 Pinhole → Start。完成後 Export .ply。

### 沒有 GPU（CPU 版，出點雲）
```
python scripts/video_to_frames.py 影片.mp4 work/frames --fps 3
python scripts/vr180_to_pinhole.py work/frames work/pin --yaws=-55,0,55 --hfov 90 --size 1024x768
python scripts/colmap_poses.py work/pin work/colmap            # 需要 pip install pycolmap，約 15 分鐘
python scripts/fuse_depth.py work/pin work/colmap/sparse/0 work/cloud.ply   # 需要 pip install open3d
python scripts/build_cloud_page.py work/cloud.ply work/site    # 產生 index.html + cloud.bin
```
拍攝要點：右眼不能被手擋到（這次影片右眼全程被擋，只能用左眼）；慢走、繞牆、走道也要拍、燈全開。
