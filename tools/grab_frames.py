"""Download the moving Times Square clips and pull the test frames, sharp to blurry.

    python tools/grab_frames.py            # -> testset/moving_*.jpg + testset/moving_preview.jpg

Clips are free Mixkit stock (mixkit.co, Mixkit License). The license doesn't allow
redistributing them on their own, so the frames are rebuilt here instead of committed.
The footage is from before AI image generators were around, so every billboard in it is
a known *real* ad: these frames test false alarms on blurry, moving footage.
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "testset"
# (clip id, frame number, note)
FRAMES = [
    (24516, 506, "night drive, sharp, dozens of billboards"),
    (24516, 114, "night drive, turning, light blur"),
    (24516, 460, "night drive, heavy motion blur on screens"),
    (22938, 90, "dusk, sharp, Broadway show billboards"),
    (22938, 696, "dusk, streaky hyperlapse blur"),
]


def sharpness(bgr: np.ndarray) -> float:
    return float(cv2.Laplacian(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())


def main() -> None:
    OUT.mkdir(exist_ok=True)
    cache = OUT / ".clips"
    cache.mkdir(exist_ok=True)
    tiles = []
    for clip, idx, note in FRAMES:
        path = cache / f"{clip}.mp4"
        if not path.exists():
            url = f"https://assets.mixkit.co/videos/{clip}/{clip}-720.mp4"
            print("downloading", url)
            urllib.request.urlretrieve(url, path)
        cap = cv2.VideoCapture(str(path))
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = cap.read()
        cap.release()
        if not ok:
            print(f"could not read frame {idx} of {clip}")
            continue
        s = sharpness(fr)
        name = f"moving_{clip}_f{idx:04d}.jpg"
        cv2.imwrite(str(OUT / name), fr, [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(f"{name}  sharpness {s:5.0f}  {note}")
        t = cv2.resize(fr, (640, 360))
        cv2.rectangle(t, (0, 0), (640, 34), (0, 0, 0), -1)
        cv2.putText(t, f"{clip} f{idx}  sharpness {s:.0f}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65,
                    (0, 255, 255), 2, cv2.LINE_AA)
        tiles.append(t)
    if tiles:
        while len(tiles) % 2:
            tiles.append(np.zeros_like(tiles[0]))
        sheet = np.vstack([np.hstack(tiles[k:k + 2]) for k in range(0, len(tiles), 2)])
        cv2.imwrite(str(OUT / "moving_preview.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])


if __name__ == "__main__":
    main()
