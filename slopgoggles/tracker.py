"""Keep boxes glued to billboards while the camera (your head) moves.

Each track owns a set of feature points inside its quad. Every frame we follow those points
with pyramidal Lucas-Kanade optical flow, fit a homography with RANSAC, and push the quad
through it. A billboard is planar, so one homography describes its motion exactly —
rotation, translation, zoom and perspective included. This runs in a few ms per frame on a
laptop CPU, independent of the cloud classifier.

On a headset with world tracking (Quest 3, Snap Specs) you'd instead lift the quad into 3D
once and let the OS keep it locked — see docs/REQUIREMENTS.md. This tracker is what you use
when you only have a 2D video stream (phone, Ray-Ban Meta camera feed, recorded footage).
"""
from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from .config import TrackingConfig
from .proposals import iou

_ids = itertools.count(1)

LK = dict(winSize=(21, 21), maxLevel=3,
          criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))


@dataclass
class Track:
    quad: np.ndarray                         # 4x2 float32, current frame coords
    id: int = field(default_factory=lambda: next(_ids))
    pts: np.ndarray | None = None            # Nx1x2 float32 feature points
    lost: int = 0
    age: int = 0
    # classification state, written by the pipeline
    status: str = "pending"                  # pending | classifying | ai | human | unknown | too_small
    score: float | None = None
    model: str = ""
    content_hash: int | None = None
    classified_at: float = 0.0
    created_at: float = field(default_factory=time.monotonic)

    @property
    def visible(self) -> bool:
        return self.lost == 0


class PlanarTracker:
    def __init__(self, cfg: TrackingConfig):
        self.cfg = cfg
        self.tracks: list[Track] = []
        self.prev_gray: np.ndarray | None = None
        self.frame_idx = 0

    # ---------------------------------------------------------------- public API

    def update(self, bgr: np.ndarray, proposals: list[np.ndarray] | None = None) -> list[Track]:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        if self.prev_gray is not None:
            for t in self.tracks:
                self._step(t, self.prev_gray, gray)
        if proposals:
            self._associate(proposals, gray)
        for t in self.tracks:
            t.age += 1
            if t.visible and (t.pts is None or len(t.pts) < self.cfg.min_inliers * 2
                              or self.frame_idx % self.cfg.reseed_every_n_frames == 0):
                self._seed(t, gray)
        self.tracks = [t for t in self.tracks if t.lost <= self.cfg.max_lost_frames]
        self.prev_gray = gray
        self.frame_idx += 1
        return self.tracks

    # ---------------------------------------------------------------- internals

    def _seed(self, t: Track, gray: np.ndarray) -> None:
        mask = np.zeros_like(gray)
        cv2.fillConvexPoly(mask, t.quad.astype(np.int32), 255)
        mask = cv2.erode(mask, None, iterations=2)       # stay off the border/background
        pts = cv2.goodFeaturesToTrack(gray, self.cfg.max_features_per_track, 0.01, 6, mask=mask)
        if pts is not None:
            t.pts = pts.astype(np.float32)

    def _step(self, t: Track, g0: np.ndarray, g1: np.ndarray) -> None:
        if t.pts is None or len(t.pts) < 4:
            t.lost += 1
            return
        p1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, t.pts, None, **LK)
        # forward-backward check rejects points that slid onto something else
        p0r, st2, _ = cv2.calcOpticalFlowPyrLK(g1, g0, p1, None, **LK)
        fb = np.linalg.norm((t.pts - p0r).reshape(-1, 2), axis=1)
        good = (st.ravel() == 1) & (st2.ravel() == 1) & (fb < 1.0)
        if good.sum() < self.cfg.min_inliers:
            t.lost += 1
            t.pts = p1[good] if good.any() else None
            return
        H, inl = cv2.findHomography(t.pts[good], p1[good], cv2.RANSAC, 3.0)
        if H is None or inl.sum() < self.cfg.min_inliers:
            t.lost += 1
            return
        t.quad = cv2.perspectiveTransform(t.quad.reshape(1, 4, 2), H).reshape(4, 2)
        t.pts = p1[good][inl.ravel() == 1].reshape(-1, 1, 2)
        t.lost = 0

    def _associate(self, proposals: list[np.ndarray], gray: np.ndarray) -> None:
        h, w = gray.shape
        for q in proposals:
            best, best_iou = None, self.cfg.iou_match
            for t in self.tracks:
                v = iou(q, t.quad)
                if v > best_iou:
                    best, best_iou = t, v
            if best is None:
                if cv2.contourArea(q) >= self.cfg.min_area_frac * w * h:
                    nt = Track(quad=q.astype(np.float32))
                    self._seed(nt, gray)
                    self.tracks.append(nt)
            elif best.lost > 0:
                # re-acquire a coasting track at the detector's position; keep its verdict
                best.quad = q.astype(np.float32)
                best.lost = 0
                self._seed(best, gray)
