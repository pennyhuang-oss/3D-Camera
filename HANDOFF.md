# 交接：在本機 GPU 電腦上跑老闆辦公室的 3D 重建

給本機 Claude Code 工作階段的說明。目標：把 Tarsier 錄的走動影片做成 Gaussian Splatting 場景，讓人可以在裡面自由走動。

## 背景（30 秒版）
- 相機：Visinse Tarsier VR180 立體相機。影片是左右並排、每眼 180°×180° 等距柱狀投影，6144×3072、30fps、HEVC。
- 這段影片（老闆辦公室，92 秒）**右眼全程被手指擋住右上角，只能用左眼**。左眼偶爾也掃到指尖，重建工具會自動忽略。
- 雲端那邊沒有 GPU，已經用 CPU 跑 COLMAP 定位驗證過流程可行；正式的 Gaussian Splatting 要在這台 GPU 電腦做。
- 相關的判斷與限制都在 `NOTES.md`。

## 影片在哪
GitHub Release：https://github.com/vincentchiu-insightsoftware/3D-Camera/releases/tag/boss-office-video
檔名 `video2026_09_30_17_15_23.mp4`（1.07 GB）。下載後放到 `work\boss.mp4`。

## 要做的事（依序）
1. 安裝：Python 3.10+、`pip install -r requirements.txt`（會裝 opencv、numpy、pillow、imageio-ffmpeg）。
2. 抽幀：`python scripts/video_to_frames.py work\boss.mp4 work\frames --fps 3` → 約 275 張 4096×2048。
3. 展開成透視圖：`python scripts/vr180_to_pinhole.py work\frames work\pin --yaws=-55,0,55 --hfov 90 --size 1536x1152` → 約 825 張，並寫出 `work\pin\camera.txt`（PINHOLE 內參）。
4. Gaussian Splatting，二選一：
   - **A. Postshot（最省事）**：https://www.jawset.com 下載安裝。New Project → 拖入 `work\pin` 資料夾 → Camera: Pinhole → Start。RTX 3060 約 20～40 分鐘。完成後 Export → `.ply` 存到 `work\boss.ply`。
   - **B. COLMAP + Nerfstudio（可程式化）**：裝 COLMAP CUDA 版；`colmap feature_extractor / sequential_matcher / mapper` 用 `work\pin`（單一 PINHOLE 相機，參數在 camera.txt）；再 `ns-process-data images` → `ns-train splatfacto` → `ns-export gaussian-splat`。
5. 結果檢查：在 Postshot 或 SuperSplat（https://playcanvas.com/supersplat/editor，瀏覽器開 .ply）裡走一圈，確認牆、桌子、椅子完整，沒有大片破洞或飄浮碎片。
6. 把 `.ply`（通常 100～500 MB）上傳到 3D-Camera repo 的同一個 Release 當附件，或放雲端硬碟，把連結貼回對話。

## 尺度
右眼被擋，沒有立體基線，重建出來的單位是任意的。校正方法：在場景裡量一段已知長度（例如門寬 0.9 m 或桌長），算出比例後在檢視器或匯出時縮放。下次拍攝右眼乾淨的話，可改用左右眼視差直接得到公尺尺度（`scripts/stereo_depth.py`、`scripts/measure.py`）。

## 雲端 CPU 驗證的發現（重要）
- COLMAP 定位率 97%（825 張定位 797 張），重投影誤差 0.87 px，看起來很好，**但相機軌跡是彎的**（手持走動的高度變化應該只有幾公分，結果卻有整體尺寸的 12%）。
  最可能的原因：我把 VR 格式假設成「每眼 180°×180° 等距柱狀投影」來展開，實際投影可能略有不同，導致展開後的透視圖有殘留畸變，COLMAP 只能用彎曲的軌跡去遷就。
- 對 Postshot 的影響：可能出現牆面彎曲、房間兩端對不起來。**Postshot 若有相機模型或畸變自動校正的選項，請開啟**；或先跑 COLMAP 時用 `--refine`（RADIAL 模型、微調焦距與畸變），再把定位結果匯入。
- 相鄰幀立體匹配（fuse_depth.py）在這段影片上效果很差：走動方向多為正前方，前後幀的視差集中在畫面中央，做不了傳統立體匹配。不要花時間在這個腳本上，Gaussian Splatting 不需要它。
- 檢查方法：在展開後的透視圖裡，牆角、門框、桌邊這些直線應該是直的；如果明顯彎曲，改 `--hfov 80` 並把 `--size` 調成 4:3 以外的比例試試，或改用相機原廠 App 匯出的普通（非 VR）影片重拍。

## 可能會遇到的問題
- `vr180_to_pinhole.py` 的 `--yaws=-55,0,55` 一定要用等號寫法，否則 argparse 會把 `-55` 當成參數名。
- 展開後 ±55° 視角的外側會有一條黑邊（超出 180° 範圍），正常，工具會忽略。
- 如果 Postshot 定位失敗（camera 數很少），把 `--fps` 提高到 5 重抽，或把 `--yaws` 改成 `-40,0,40`。
- 影片後段如果走太快會糊，Postshot 會自動剔除，但破洞會多；必要時補拍。
- 需要更小的圖以加速：`--size 1024x768`。

## 雲端那邊已經做的（不用重做）
- 13 張定點照片的深度分析、AI 改裝潢頁、手建 3D 示意模型（連結在 README.md）。
- CPU 版 COLMAP 定位 + 相鄰幀深度融合腳本（`colmap_poses.py`、`fuse_depth.py`、`build_cloud_page.py`），用來出點雲，品質不如 Gaussian Splatting，僅供驗證。

## 補拍建議（給下次）
右眼別被手擋到（用自拍桿或腳架手持）、慢走、沿牆繞、走道要拍、燈全開、放一把拉開 1 m 的捲尺在地上入鏡。
