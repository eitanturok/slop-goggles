"""AI-image detectors: the real Pangram client and a mock for offline development.

Every detector takes a BGR uint8 crop and returns a Verdict. Calls are blocking; the
pipeline runs them on a worker thread so tracking and drawing never wait on the network.
"""
from __future__ import annotations

import json
import time
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

import cv2
import numpy as np

from .config import PangramConfig


@dataclass
class Verdict:
    ai_score: float                 # 0 = human, 1 = AI
    label: str                      # "ai" | "human" | "unknown"
    model: str
    latency_s: float
    heatmap: np.ndarray | None = None   # HxW float in [0,1], if the model returned one
    raw: dict | None = None


class Detector(Protocol):
    def classify(self, bgr: np.ndarray, model: str) -> Verdict: ...


# --------------------------------------------------------------------------- Pangram


class PangramImageDetector:
    """Thin client for the Pangram image API.

    VERIFY BEFORE RELYING ON THIS: Pangram's public API reference only documents text
    endpoints (task + poll). The image endpoint, field names and heatmap format below are
    a best guess modelled on those, and every guess is isolated in `_post` and
    `_normalize` so you only fix two functions once you have the real docs.
    """

    def __init__(self, cfg: PangramConfig):
        if not cfg.api_key:
            raise ValueError("PANGRAM_API_KEY is not set")
        if not cfg.image_url:
            raise ValueError("PANGRAM_IMAGE_URL is not set (see docs/REQUIREMENTS.md)")
        self.cfg = cfg

    def classify(self, bgr: np.ndarray, model: str) -> Verdict:
        ok, jpg = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
        if not ok:
            raise RuntimeError("JPEG encode failed")
        t0 = time.monotonic()
        body = self._post(jpg.tobytes(), model)
        if "task_id" in body and "stage" not in body:   # async style, like the text API
            body = self._poll(body["task_id"])
        v = self._normalize(body, model)
        v.latency_s = time.monotonic() - t0
        return v

    # -- the parts to adjust against the real API ---------------------------------

    def _post(self, jpeg: bytes, model: str) -> dict:
        boundary = uuid.uuid4().hex
        parts = [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n{model}\r\n".encode(),
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"frame.jpg\"\r\n"
            f"Content-Type: image/jpeg\r\n\r\n".encode() + jpeg + b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ]
        req = urllib.request.Request(
            self.cfg.image_url,
            data=b"".join(parts),
            method="POST",
            headers={
                "x-api-key": self.cfg.api_key,
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
        )
        return self._send(req)

    def _poll(self, task_id: str) -> dict:
        deadline = time.monotonic() + self.cfg.timeout_s
        url = self.cfg.image_url.rstrip("/") + f"/{task_id}"
        while time.monotonic() < deadline:
            body = self._send(urllib.request.Request(url, headers={"x-api-key": self.cfg.api_key}))
            stage = body.get("stage", "")
            if stage in ("STAGE_SUCCESS", "STAGE_FAILED") or "status" in body and body["status"] != "pending":
                return body
            time.sleep(self.cfg.poll_interval_s)
        raise TimeoutError(f"Pangram task {task_id} did not finish in {self.cfg.timeout_s}s")

    def _send(self, req: urllib.request.Request) -> dict:
        with urllib.request.urlopen(req, timeout=self.cfg.timeout_s) as r:
            return json.loads(r.read().decode())

    @staticmethod
    def _normalize(body: dict, model: str) -> Verdict:
        res: Any = body.get("result", body)
        if isinstance(res, list) and res:
            res = res[0]
        score = None
        for k in ("ai_likelihood", "ai_score", "score", "fraction_ai", "probability_ai"):
            if isinstance(res, dict) and isinstance(res.get(k), (int, float)):
                score = float(res[k])
                break
        label_txt = str(res.get("prediction_short") or res.get("prediction") or "").lower() if isinstance(res, dict) else ""
        if score is None:
            score = 1.0 if "ai" in label_txt else 0.0 if "human" in label_txt else 0.5
        heat = None
        hm = res.get("heatmap") if isinstance(res, dict) else None
        if isinstance(hm, list):
            heat = np.clip(np.asarray(hm, dtype=np.float32), 0, 1)
        label = "ai" if score >= 0.5 else "human"
        return Verdict(score, label, model, 0.0, heat, body)


# --------------------------------------------------------------------------- mock


class MockDetector:
    """Offline stand-in. Calls anything whose mean saturation is high 'AI' so you can
    tune tracking and the overlay without spending credits. Adds fake network latency."""

    def __init__(self, latency_s: float = 0.6, seed: int = 0):
        self.latency_s = latency_s
        self.rng = np.random.default_rng(seed)

    def classify(self, bgr: np.ndarray, model: str) -> Verdict:
        time.sleep(self.latency_s * (0.7 + 0.6 * self.rng.random()))
        sat = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[..., 1].mean() / 255.0
        score = float(np.clip((sat - 0.25) * 2.5, 0, 1))
        return Verdict(score, "ai" if score >= 0.5 else "human", f"mock:{model}", self.latency_s)
