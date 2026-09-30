#!/usr/bin/env python3
"""把 Tarsier 的左右並排 (SBS) 照片拆成左眼、右眼兩張。

用法: python scripts/split_eyes.py <照片資料夾> <輸出資料夾>
輸出: <輸出資料夾>/left/xxx.jpg, <輸出資料夾>/right/xxx.jpg
"""
import sys, pathlib, cv2

def split(src, dst):
    src, dst = pathlib.Path(src), pathlib.Path(dst)
    (dst / "left").mkdir(parents=True, exist_ok=True)
    (dst / "right").mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in src.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    for p in files:
        im = cv2.imread(str(p))
        h, w = im.shape[:2]
        half = w // 2
        cv2.imwrite(str(dst / "left" / p.name), im[:, :half], [cv2.IMWRITE_JPEG_QUALITY, 97])
        cv2.imwrite(str(dst / "right" / p.name), im[:, half:], [cv2.IMWRITE_JPEG_QUALITY, 97])
        print(f"{p.name}: {w}x{h} -> 每眼 {half}x{h}")
    print(f"完成 {len(files)} 張")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    split(sys.argv[1], sys.argv[2])
