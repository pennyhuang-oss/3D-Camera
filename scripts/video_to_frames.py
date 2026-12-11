#!/usr/bin/env python3
"""從 Tarsier 影片抽幀（用 pip 安裝的 imageio-ffmpeg，不用另外裝 ffmpeg）。

用法: python scripts/video_to_frames.py <影片> <輸出資料夾> [--fps 3] [--width 4096]
--width 是整張左右並排畫面的寬度；4096 表示每眼 2048。
"""
import sys, argparse, pathlib, subprocess
import imageio_ffmpeg

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('video'); ap.add_argument('out'); ap.add_argument('--fps', type=float, default=3); ap.add_argument('--width', type=int, default=4096)
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, '-hide_banner', '-loglevel', 'error', '-i', a.video, '-vf', f'fps={a.fps},scale={a.width}:-1', '-q:v', '2', str(out / 'f_%04d.jpg')]
    subprocess.run(cmd, check=True)
    n = len(list(out.glob('f_*.jpg')))
    print(f'抽出 {n} 幀 → {out}')

if __name__ == '__main__':
    main()
