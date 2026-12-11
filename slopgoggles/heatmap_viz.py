"""Render a Pangram heatmap the way the glasses should show it: the AI part of the scene
outlined and tinted red, everything else left alone and marked "not AI"."""
from __future__ import annotations

import cv2
import numpy as np


def ai_regions(heat: np.ndarray, shape: tuple[int, int], threshold: float = 0.5,
               min_area_frac: float = 0.002) -> list[tuple[np.ndarray, float]]:
    """Heatmap (any size, values 0..1) -> [(contour in image px, mean heat inside)]."""
    h, w = shape[:2]
    heat = cv2.resize(heat.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    mask = (heat >= threshold).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in contours:
        if cv2.contourArea(c) < min_area_frac * w * h:
            continue
        m = np.zeros((h, w), np.uint8)
        cv2.drawContours(m, [c], -1, 1, -1)
        out.append((c, float(heat[m == 1].mean())))
    return out


def render(bgr: np.ndarray, heat: np.ndarray, whole_score: float | None = None,
           threshold: float = 0.5, caption: str = "") -> np.ndarray:
    h, w = bgr.shape[:2]
    scale = max(1.0, w / 1280)
    heat_full = cv2.resize(heat.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    regions = ai_regions(heat, (h, w), threshold)

    # red tint proportional to heat, only where it's above a floor so clean areas stay clean
    alpha = np.clip((heat_full - 0.25) / 0.75, 0, 1)[..., None] * 0.45
    red = np.zeros_like(bgr)
    red[:] = (40, 40, 235)
    out = (bgr * (1 - alpha) + red * alpha).astype(np.uint8)

    thick = int(4 * scale)
    font = cv2.FONT_HERSHEY_SIMPLEX
    fs, ft = 0.9 * scale, max(2, int(2 * scale))
    for c, s in regions:
        x, y, bw, bh = cv2.boundingRect(c)
        cv2.rectangle(out, (x, y), (x + bw, y + bh), (40, 40, 235), thick, cv2.LINE_AA)
        text = f"AI {s * 100:.0f}%"
        (tw, th), _ = cv2.getTextSize(text, font, fs, ft)
        ly = max(th + 12, y)
        cv2.rectangle(out, (x, ly - th - 12), (x + tw + 14, ly), (40, 40, 235), -1)
        cv2.putText(out, text, (x + 7, ly - 7), font, fs, (255, 255, 255), ft, cv2.LINE_AA)

    # footer
    bar_h = int(44 * scale)
    bar = np.full((bar_h, w, 3), 24, np.uint8)
    if regions:
        summary = f"{len(regions)} AI region(s) flagged · rest of scene: not AI"
    else:
        summary = "No AI detected"
    if whole_score is not None:
        summary += f" · whole-image score {whole_score * 100:.0f}%"
    if caption:
        summary = f"{caption} · {summary}"
    cv2.putText(bar, summary, (int(12 * scale), int(29 * scale)), font, 0.65 * scale, (235, 235, 235),
                max(1, int(1.5 * scale)), cv2.LINE_AA)
    return np.vstack([out, bar])


def heatmap_from_image(path: str) -> np.ndarray:
    """Load a heatmap saved as an image (e.g. downloaded from the Pangram dashboard).
    Bright/red = AI. Uses the red channel minus blue, which works for both grayscale and
    the usual blue-to-red colour maps."""
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(path)
    b, g, r = [c.astype(np.float32) / 255 for c in cv2.split(img)]
    if np.allclose(b, r, atol=0.02):
        return r
    return np.clip(r - b * 0.5, 0, 1)
