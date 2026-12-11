"""Where might AI images be? Proposers return candidate quads (4x2 float32, clockwise
from top-left) in frame pixel coordinates.

Billboards, screens and posters are flat rectangles, which is what makes this tractable:
find the rectangle once, then a homography keeps it locked as your head moves.
"""
from __future__ import annotations

from typing import Protocol

import cv2
import numpy as np


class Proposer(Protocol):
    def propose(self, bgr: np.ndarray) -> list[np.ndarray]: ...


def order_quad(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype(np.float32)
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]], np.float32)


class RectangleProposer:
    """Classic CV: closed 4-sided convex contours. Works for framed posters and lit screens,
    misses billboards that blend into the facade. Zero dependencies, good enough to develop
    the rest of the pipeline. Swap for YoloWorldProposer for real streets."""

    def __init__(self, min_area_frac: float = 0.01, max_area_frac: float = 0.9):
        self.min_area_frac = min_area_frac
        self.max_area_frac = max_area_frac

    def propose(self, bgr: np.ndarray) -> list[np.ndarray]:
        h, w = bgr.shape[:2]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 50, 150)
        edges = cv2.dilate(edges, None, iterations=1)
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        out: list[np.ndarray] = []
        for c in contours:
            area = cv2.contourArea(c)
            if not (self.min_area_frac * w * h <= area <= self.max_area_frac * w * h):
                continue
            approx = cv2.approxPolyDP(c, 0.03 * cv2.arcLength(c, True), True)
            if len(approx) == 4 and cv2.isContourConvex(approx):
                out.append(order_quad(approx))
        return nms_quads(out, 0.5)


class YoloWorldProposer:
    """Open-vocabulary detector prompted with the things that carry ads.
    `pip install ultralytics` and it downloads weights on first use. Returns axis-aligned
    boxes as quads; the tracker's homography handles perspective after that."""

    PROMPTS = ["billboard", "advertisement", "digital screen", "poster", "television screen"]

    def __init__(self, weights: str = "yolov8s-worldv2.pt", conf: float = 0.15):
        from ultralytics import YOLOWorld  # lazy: optional dependency
        self.model = YOLOWorld(weights)
        self.model.set_classes(self.PROMPTS)
        self.conf = conf

    def propose(self, bgr: np.ndarray) -> list[np.ndarray]:
        r = self.model.predict(bgr, conf=self.conf, verbose=False)[0]
        return [box_to_quad(*b) for b in r.boxes.xyxy.cpu().numpy()]


class HeatmapProposer:
    """Turn a Pangram heatmap into regions. Sending one full frame to Image 1.0 costs $0.25
    and tells you *where* the AI is, which finds AI content that isn't a neat rectangle."""

    def __init__(self, threshold: float = 0.5, min_area_frac: float = 0.005):
        self.threshold = threshold
        self.min_area_frac = min_area_frac

    def from_heatmap(self, heat: np.ndarray, frame_shape: tuple[int, int]) -> list[np.ndarray]:
        h, w = frame_shape[:2]
        heat = cv2.resize(heat.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
        mask = (heat >= self.threshold).astype(np.uint8)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        quads = []
        for c in contours:
            if cv2.contourArea(c) < self.min_area_frac * w * h:
                continue
            quads.append(order_quad(cv2.boxPoints(cv2.minAreaRect(c))))
        return quads


def box_to_quad(x0, y0, x1, y1) -> np.ndarray:
    return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], np.float32)


def quad_bbox(q: np.ndarray) -> tuple[float, float, float, float]:
    return float(q[:, 0].min()), float(q[:, 1].min()), float(q[:, 0].max()), float(q[:, 1].max())


def iou(a: np.ndarray, b: np.ndarray) -> float:
    ax0, ay0, ax1, ay1 = quad_bbox(a)
    bx0, by0, bx1, by1 = quad_bbox(b)
    iw, ih = max(0.0, min(ax1, bx1) - max(ax0, bx0)), max(0.0, min(ay1, by1) - max(ay0, by0))
    inter = iw * ih
    union = (ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter
    return inter / union if union > 0 else 0.0


def nms_quads(quads: list[np.ndarray], thresh: float) -> list[np.ndarray]:
    quads = sorted(quads, key=lambda q: -cv2.contourArea(q))
    keep: list[np.ndarray] = []
    for q in quads:
        if all(iou(q, k) < thresh for k in keep):
            keep.append(q)
    return keep
