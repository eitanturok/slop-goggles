"""One photo in, one annotated photo out: the AI part boxed and tinted, the rest marked
"not AI".

    # with the API (Image 1.0, $0.25 per photo, returns the heatmap)
    python tools/highlight.py photos/ai_bodega_menu_01.jpg

    # every photo in a folder
    python tools/highlight.py photos/ --out highlighted/

    # no API key yet: use a heatmap image saved from the Pangram web dashboard
    python tools/highlight.py photo.jpg --heatmap photo_heatmap.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slopgoggles.config import PangramConfig  # noqa: E402
from slopgoggles.heatmap_viz import heatmap_from_image, render  # noqa: E402

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="photo or folder of photos")
    ap.add_argument("--out", default="highlighted", help="output folder")
    ap.add_argument("--heatmap", help="heatmap image to use instead of calling the API (single photo only)")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--max", type=int, default=25, help="stop after this many API calls")
    args = ap.parse_args()

    src = Path(args.input)
    photos = sorted(p for p in src.iterdir() if p.suffix.lower() in EXTS) if src.is_dir() else [src]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    det = None
    if not args.heatmap:
        from slopgoggles.detector import PangramImageDetector
        cfg = PangramConfig()
        det = PangramImageDetector(cfg)
        print(f"Using {cfg.full_model}: ${0.25 * min(len(photos), args.max):.2f} for {min(len(photos), args.max)} photo(s)")

    for p in photos[: args.max]:
        img = cv2.imread(str(p))
        if img is None:
            print(f"skip {p.name}: can't read (HEIC? convert to JPG first)")
            continue
        if args.heatmap:
            heat, score = heatmap_from_image(args.heatmap), None
        else:
            v = det.classify(img, det.cfg.full_model)
            if v.heatmap is None:
                print(f"{p.name}: score {v.ai_score:.2f} but no heatmap in the response; check _normalize")
                continue
            heat, score = v.heatmap, v.ai_score
        out = render(img, heat, score, args.threshold, caption=p.stem)
        dst = out_dir / f"{p.stem}_highlighted.jpg"
        cv2.imwrite(str(dst), out, [cv2.IMWRITE_JPEG_QUALITY, 90])
        print(f"{p.name}: wrote {dst}" + ("" if score is None else f" (AI {score * 100:.0f}%)"))


if __name__ == "__main__":
    main()
