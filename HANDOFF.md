# 交接：在本機 GPU 電腦上跑老闆辦公室的 3D 重建

給本機 Claude Code 工作階段的說明。目標：把 Tarsier 錄的走動影片做成 Gaussian Splatting 場景，讓人可以在裡面自由走動。

## 本機已完成（2026-10-01）
- 影片改用重拍的第二支 `video2026_09_30_18_02_26.mp4`（114 秒、6144×3072、**兩眼都乾淨**），放在 `D:\3D Camera\老闆辦公室\`。
- 流程：`video_to_frames.py --fps 3 --width 6144` → `vr180_to_pinhole.py --eye both --size 1536x1152` → `colmap_gpu.py`（COLMAP 4.2.1 CUDA，sequential + loop detection，global_mapper）→ `scale_model.py`（左右眼基線 0.065 m 估計值 → 公尺）→ Brush 0.3.0 訓練 30k 步 → `work\boss.ply`。
- 結果：2058 張定位 2055 張、單一模型、15.9 萬稀疏點、重投影誤差 1.14 px；Brush 訓練 13 分鐘，.ply 340 MB，已上傳到 3D-Camera 的 boss-office-video Release：https://github.com/vincentchiu-insightsoftware/3D-Camera/releases/download/boss-office-video/boss_office_gaussian_splat_2026-10-01.ply
- 網頁版檢視器（Claude Artifact，私人）：https://claude.ai/artifact/A4mp9d5wS8E11RbV38SAaF；做法見 README「網頁版檢視器」。
- **Postshot 沒用上**：Free 版不能匯出 .ply（Indie 付費）、CLI 是 Studio 付費、限非商業用途。安裝檔在 `C:\Users\Vincent Chiu\tools\Postshot-1.1.69.exe`，要裝得手動接受 EULA。
- 坑：電腦睡眠會把 COLMAP 暫停（這次停了 16 小時），長時間跑之前先關掉睡眠或用 keep-awake。Git Bash 的 `python` 是 WindowsApps 的空殼，要用 `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`。
- 尺度：基線 0.065 m 是估計值，模型裡的公尺數請用門寬或桌長再校一次；相機軌跡在三軸的範圍 13.9 / 24.5 / 9.3 m。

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
- COLMAP 定位率 97%（825 張定位 797 張），重投影誤差 0.87 px。第二次用 `--refine` 讓 COLMAP 自己微調焦距與畸變，結果焦距只從 512 變成 512.4、畸變接近 0：**代表「每眼 180°×180° 等距柱狀投影」的展開假設是對的**，透視圖可以直接給 Postshot 用。
- 稀疏點雲俯視圖看得到房間的四面牆輪廓，相機軌跡在房間中段；相機高度起伏較大是拍攝者真的有抬高、放低鏡頭，不是重建錯誤。
- 因此 Postshot 應該能正常做出結果；若仍出現彎曲，再開畸變校正。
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
