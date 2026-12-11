"""Measure what we can't look up: Pangram image API latency and how it scores photos of
screens. Point it at a folder of phone photos (some known-AI ads, some known-real) and it
prints per-image score and latency.

    PANGRAM_API_KEY=... PANGRAM_IMAGE_URL=... python tools/bench_pangram.py photos/ --model image-flash-1.0

Costs $0.05 (Flash) or $0.25 (Image 1.0) per image.
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slopgoggles.config import PangramConfig  # noqa: E402
from slopgoggles.detector import PangramImageDetector  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--model", default=PangramConfig().fast_model)
    ap.add_argument("--max", type=int, default=20, help="stop after this many images")
    args = ap.parse_args()
    det = PangramImageDetector(PangramConfig())
    paths = sorted(p for p in Path(args.folder).iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})
    lats = []
    for p in paths[: args.max]:
        img = cv2.imread(str(p))
        if img is None:
            continue
        v = det.classify(img, args.model)
        lats.append(v.latency_s)
        hm = "" if v.heatmap is None else f" heatmap {v.heatmap.shape}"
        print(f"{p.name:40s} ai={v.ai_score:.3f} {v.label:6s} {v.latency_s * 1000:6.0f} ms{hm}")
    if lats:
        print(f"\nlatency median {statistics.median(lats) * 1000:.0f} ms, max {max(lats) * 1000:.0f} ms over {len(lats)} calls")


if __name__ == "__main__":
    main()
