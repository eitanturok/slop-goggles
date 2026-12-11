"""python -m slopgoggles --source 0            # webcam (or phone via Continuity Camera / DroidCam)
   python -m slopgoggles --source walk.mp4 --mock --out annotated.mp4
"""
from __future__ import annotations

import argparse
import time

import cv2

from .config import Config
from .detector import MockDetector, PangramImageDetector
from .overlay import draw
from .pipeline import Pipeline
from .proposals import RectangleProposer


def main() -> None:
    ap = argparse.ArgumentParser(prog="slopgoggles")
    ap.add_argument("--source", default="0", help="camera index, video file, or RTSP/HTTP stream URL")
    ap.add_argument("--mock", action="store_true", help="use the offline mock detector (no credits)")
    ap.add_argument("--yolo", action="store_true", help="use YOLO-World proposals (pip install ultralytics)")
    ap.add_argument("--out", help="write annotated video here")
    ap.add_argument("--no-window", action="store_true")
    ap.add_argument("--show-human", action="store_true")
    ap.add_argument("--cap", type=float, help="session spending cap in USD")
    args = ap.parse_args()

    cfg = Config()
    if args.cap is not None:
        cfg.cost.session_cap_usd = args.cap
    detector = MockDetector() if args.mock else PangramImageDetector(cfg.pangram)
    if args.yolo:
        from .proposals import YoloWorldProposer
        proposer = YoloWorldProposer()
    else:
        proposer = RectangleProposer(cfg.tracking.min_area_frac)
    pipe = Pipeline(cfg, proposer, detector)

    src = int(args.source) if args.source.isdigit() else args.source
    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        raise SystemExit(f"cannot open {args.source}")
    writer = None
    fps_ema, t_prev = 0.0, time.monotonic()
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            tracks = pipe.process(frame)
            now = time.monotonic()
            fps_ema = 0.9 * fps_ema + 0.1 / max(now - t_prev, 1e-6)
            t_prev = now
            n_ai = sum(t.status == "ai" for t in tracks)
            hud = f"{fps_ema:4.0f} fps | {len(tracks)} tracked | {n_ai} AI | {pipe.budget.summary()}"
            vis = draw(frame, tracks, args.show_human, hud)
            if args.out:
                if writer is None:
                    h, w = vis.shape[:2]
                    writer = cv2.VideoWriter(args.out, cv2.VideoWriter_fourcc(*"mp4v"),
                                             cap.get(cv2.CAP_PROP_FPS) or 30, (w, h))
                writer.write(vis)
            if not args.no_window:
                cv2.imshow("slop goggles", vis)
                if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                    break
    finally:
        cap.release()
        if writer:
            writer.release()
        pipe.close()
        cv2.destroyAllWindows()
    lat = sorted(pipe.latencies)
    if lat:
        print(f"classifier latency p50={lat[len(lat) // 2]:.2f}s p90={lat[int(len(lat) * 0.9)]:.2f}s")
    print("spent", pipe.budget.summary())
    for e in pipe.errors[:5]:
        print("error:", e)


if __name__ == "__main__":
    main()
