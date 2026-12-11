"""Draw the boxes. Colours are BGR."""
from __future__ import annotations

import cv2
import numpy as np

from .tracker import Track

STYLE = {
    "ai": ((40, 40, 235), 4, "AI"),
    "human": ((90, 200, 90), 1, None),          # thin, unlabeled: don't clutter real stuff
    "classifying": ((200, 200, 200), 2, "checking…"),
    "pending": ((160, 160, 160), 1, None),
    "too_small": ((120, 120, 120), 1, "closer"),
    "unknown": ((0, 200, 255), 2, "?"),
}


def draw(frame: np.ndarray, tracks: list[Track], show_human: bool = False, hud: str = "") -> np.ndarray:
    out = frame.copy()
    for t in tracks:
        if t.status == "human" and not show_human:
            continue
        color, thick, text = STYLE.get(t.status, STYLE["pending"])
        if not t.visible:
            thick = 1
        pts = t.quad.astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(out, [pts], True, color, thick, cv2.LINE_AA)
        if text:
            if t.status == "ai" and t.score is not None:
                text = f"AI {t.score * 100:.0f}%"
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
            # keep the label on screen even when the billboard's corner isn't
            x = int(np.clip(t.quad[:, 0].min(), 0, out.shape[1] - tw - 10))
            y = int(np.clip(t.quad[:, 1].min(), th + 10, out.shape[0]))
            cv2.rectangle(out, (x, max(0, y - th - 10)), (x + tw + 10, y), color, -1)
            cv2.putText(out, text, (x + 5, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    if hud:
        cv2.putText(out, hud, (12, out.shape[0] - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
    return out
