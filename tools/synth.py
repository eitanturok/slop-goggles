"""Synthetic 'head moving past billboards' footage with ground-truth quads, for tests and
for tuning the tracker without leaving your desk."""
from __future__ import annotations

import math

import cv2
import numpy as np

W, H = 1280, 720


def _texture(h, w, rng, saturated: bool) -> np.ndarray:
    small = rng.integers(0, 255, (h // 16, w // 16, 3), dtype=np.uint8)
    img = cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
    for _ in range(40):
        c = tuple(int(x) for x in rng.integers(0, 255, 3))
        p = (int(rng.integers(0, w)), int(rng.integers(0, h)))
        cv2.circle(img, p, int(rng.integers(8, 60)), c, -1)
        cv2.putText(img, "SALE", (int(rng.integers(0, w - 80)), int(rng.integers(30, h))),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255 - c[0], 255 - c[1], 255 - c[2]), 3)
    if not saturated:
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        img = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
    return img


def make_world(seed: int = 0):
    """A 2800x1400 'street' with two billboards. Returns world image and their quads."""
    rng = np.random.default_rng(seed)
    world = cv2.resize(rng.integers(40, 110, (70, 120, 3), dtype=np.uint8), (2800, 1400),
                       interpolation=cv2.INTER_NEAREST)
    world = cv2.GaussianBlur(world, (0, 0), 3)
    boards = {
        "ai": (np.array([[450, 320], [950, 320], [950, 700], [450, 700]], np.float32), True),
        "human": (np.array([[1150, 380], [1650, 380], [1650, 760], [1150, 760]], np.float32), False),
    }
    quads = {}
    for name, (q, sat) in boards.items():
        x0, y0 = q[0].astype(int)
        x1, y1 = q[2].astype(int)
        world[y0:y1, x0:x1] = _texture(y1 - y0, x1 - x0, rng, sat)
        cv2.rectangle(world, (x0 - 6, y0 - 6), (x1 + 6, y1 + 6), (20, 20, 20), 12)
        quads[name] = q
    return world, quads


def camera(t: float) -> np.ndarray:
    """World->frame homography for a wobbly walk: pan, bob, roll, zoom, slight yaw."""
    pan = 330 + 120 * t
    bob = 25 * math.sin(2 * math.pi * 1.8 * t)
    roll = math.radians(4 * math.sin(2 * math.pi * 0.7 * t))
    zoom = 0.85 + 0.15 * math.sin(2 * math.pi * 0.3 * t)
    yaw = 0.00008 * math.sin(2 * math.pi * 0.5 * t)
    c, s = math.cos(roll) * zoom, math.sin(roll) * zoom
    T = np.array([[1, 0, -pan], [0, 1, -250 - bob], [0, 0, 1]])
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    P = np.array([[1, 0, 0], [0, 1, 0], [yaw, 0, 1]])
    return P @ R @ T


def frames(n: int = 90, fps: float = 30.0, seed: int = 0):
    world, quads = make_world(seed)
    for i in range(n):
        Hm = camera(i / fps)
        img = cv2.warpPerspective(world, Hm, (W, H))
        gt = {k: cv2.perspectiveTransform(q.reshape(1, 4, 2), Hm).reshape(4, 2) for k, q in quads.items()}
        yield img, gt


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "synthetic_walk.mp4"
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), 30, (W, H))
    for img, _ in frames(150):
        vw.write(img)
    vw.release()
    print("wrote", out)
