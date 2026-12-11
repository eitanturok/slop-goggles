"""Glue: frames in, tracked + labelled quads out.

    camera frame ──► tracker (every frame, ~ms) ──► overlay
          │                 ▲
          └─► proposer (every N frames)
                            │
          rectified crops ──► worker thread ──► Pangram (100s of ms – s) ──► track.status

The render path never blocks on the network: a box appears grey ("checking") the moment a
candidate is found, follows the billboard, and turns red when the verdict lands.
"""
from __future__ import annotations

import queue
import threading
import time

import cv2
import numpy as np

from .budget import Budget
from .config import Config
from .detector import Detector
from .proposals import Proposer
from .tracker import PlanarTracker, Track


def rectify(bgr: np.ndarray, quad: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Undo perspective so Pangram sees the billboard face-on."""
    w, h = size
    dst = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], np.float32)
    M = cv2.getPerspectiveTransform(quad.astype(np.float32), dst)
    return cv2.warpPerspective(bgr, M, (w, h), flags=cv2.INTER_LINEAR)


def quad_sides(q: np.ndarray) -> tuple[float, float]:
    w = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    h = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    return float(w), float(h)


def dhash(bgr: np.ndarray) -> int:
    g = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (9, 8), interpolation=cv2.INTER_AREA)
    bits = (g[:, 1:] > g[:, :-1]).ravel()
    return int("".join("1" if b else "0" for b in bits), 2)


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


class Pipeline:
    def __init__(self, cfg: Config, proposer: Proposer, detector: Detector, budget: Budget | None = None):
        self.cfg = cfg
        self.proposer = proposer
        self.detector = detector
        self.budget = budget or Budget(cfg.cost.session_cap_usd, cfg.cost.max_calls_per_minute)
        self.tracker = PlanarTracker(cfg.tracking)
        self.cache: dict[int, tuple[str, float, str]] = {}   # dhash -> (label, score, model)
        self.jobs: queue.Queue = queue.Queue(maxsize=8)
        self.latencies: list[float] = []
        self.errors: list[str] = []
        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._work, daemon=True)
        self._worker.start()

    def close(self) -> None:
        self._stop.set()
        self.jobs.put(None)
        self._worker.join(timeout=2)

    # ------------------------------------------------------------------ per frame

    def process(self, bgr: np.ndarray) -> list[Track]:
        props = None
        if self.tracker.frame_idx % self.cfg.tracking.propose_every_n_frames == 0:
            props = self.proposer.propose(bgr)
        tracks = self.tracker.update(bgr, props)
        now = time.monotonic()
        for t in tracks:
            if t.visible:
                self._maybe_classify(t, bgr, now)
        return tracks

    def _maybe_classify(self, t: Track, bgr: np.ndarray, now: float) -> None:
        cc = self.cfg.classify
        if t.status == "classifying":
            return
        # Only judge what we can fully see. A half-visible billboard would be sent with black
        # padding, which both wastes a call and looks like "new content" to the change check.
        fh, fw = bgr.shape[:2]
        m = 2.0
        if (t.quad[:, 0].min() < m or t.quad[:, 1].min() < m
                or t.quad[:, 0].max() > fw - m or t.quad[:, 1].max() > fh - m):
            return
        w, h = quad_sides(t.quad)
        if min(w, h) < cc.min_side_px:
            if t.status == "pending":
                t.status = "too_small"     # walk closer; re-evaluated every frame
            return
        if t.status == "too_small":
            t.status = "pending"
        crop = rectify(bgr, t.quad, cc.rectified_size)
        hsh = dhash(crop)
        if t.status != "pending":
            changed = t.content_hash is not None and hamming(hsh, t.content_hash) > cc.content_change_bits
            stale = now - t.classified_at > cc.recheck_after_s
            if not (changed or stale):
                return
        for k, v in self.cache.items():              # seen this exact ad before? free.
            if hamming(k, hsh) <= 4:
                t.status, t.score, t.model = v
                t.content_hash, t.classified_at = hsh, now
                return
        if not self.budget.try_spend(self.cfg.cost.fast_usd):
            return
        t.status = "classifying"
        t.content_hash = hsh
        try:
            self.jobs.put_nowait((t, crop, hsh, self.cfg.pangram.fast_model, self.cfg.cost.fast_usd))
        except queue.Full:
            self.budget.refund(self.cfg.cost.fast_usd)
            t.status = "pending"

    # ------------------------------------------------------------------ worker

    def _work(self) -> None:
        cc = self.cfg.classify
        while not self._stop.is_set():
            job = self.jobs.get()
            if job is None:
                return
            t, crop, hsh, model, cost = job
            try:
                v = self.detector.classify(crop, model)
            except Exception as e:  # network, auth, schema — keep the overlay alive
                self.budget.refund(cost)
                self.errors.append(f"{type(e).__name__}: {e}")
                t.status = "unknown"
                t.classified_at = time.monotonic()
                continue
            self.latencies.append(v.latency_s)
            uncertain = cc.human_threshold < v.ai_score < cc.ai_threshold
            if uncertain and cc.escalate_uncertain and model == self.cfg.pangram.fast_model \
                    and self.budget.try_spend(self.cfg.cost.full_usd):
                self.jobs.put((t, crop, hsh, self.cfg.pangram.full_model, self.cfg.cost.full_usd))
                continue
            label = "ai" if v.ai_score >= cc.ai_threshold else "human" if v.ai_score <= cc.human_threshold \
                else ("ai" if v.ai_score >= 0.5 else "human")
            t.status, t.score, t.model = label, v.ai_score, v.model
            t.classified_at = time.monotonic()
            self.cache[hsh] = (label, v.ai_score, v.model)
