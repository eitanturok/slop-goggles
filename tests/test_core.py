import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import synth  # noqa: E402
from slopgoggles.budget import Budget  # noqa: E402
from slopgoggles.config import Config, TrackingConfig  # noqa: E402
from slopgoggles.detector import MockDetector, PangramImageDetector  # noqa: E402
from slopgoggles.pipeline import Pipeline  # noqa: E402
from slopgoggles.proposals import RectangleProposer, iou  # noqa: E402
from slopgoggles.tracker import PlanarTracker  # noqa: E402


def corner_err(a, b):
    return float(np.linalg.norm(a - b, axis=1).max())


def test_tracker_stays_locked_under_head_motion():
    """Seed with ground truth on frame 0, never re-detect, check corners stay within a few px."""
    tr = PlanarTracker(TrackingConfig(propose_every_n_frames=10**9))
    errs = []
    for i, (img, gt) in enumerate(synth.frames(90)):
        tracks = tr.update(img, [gt["ai"]] if i == 0 else None)
        assert len(tracks) == 1
        errs.append(corner_err(tracks[0].quad, gt["ai"]))
    assert max(errs) < 6.0, f"drifted: max corner error {max(errs):.1f}px"


def test_proposer_finds_billboards():
    img, gt = next(synth.frames(1))
    props = RectangleProposer().propose(img)
    for name in ("ai", "human"):
        assert max(iou(p, gt[name]) for p in props) > 0.7, name


def test_budget_caps_spend_and_rate():
    now = [0.0]
    b = Budget(0.20, 3, clock=lambda: now[0])
    assert all(b.try_spend(0.05) for _ in range(3))
    assert not b.try_spend(0.05)          # rate limit
    now[0] = 61
    assert b.try_spend(0.05)              # window rolled
    assert not b.try_spend(0.05)          # $ cap (0.20)
    assert abs(b.spent - 0.20) < 1e-9


def test_end_to_end_mock_labels_and_is_cheap():
    cfg = Config()
    cfg.tracking.propose_every_n_frames = 10
    cfg.cost.session_cap_usd = 1.0
    pipe = Pipeline(cfg, RectangleProposer(), MockDetector(latency_s=0.05))
    tracks = []
    for img, _ in synth.frames(60):
        tracks = pipe.process(img)
        time.sleep(0.005)
    time.sleep(0.5)
    tracks = pipe.process(img)
    pipe.close()
    labels = sorted(t.status for t in tracks if t.status in ("ai", "human"))
    assert labels == ["ai", "human"], [(t.id, t.status) for t in tracks]
    # two billboards over 60 frames should cost a handful of calls, not 60
    assert pipe.budget.calls <= 6, pipe.budget.calls


def test_pangram_response_normalizer_handles_shapes():
    v = PangramImageDetector._normalize({"result": {"ai_likelihood": 0.93, "heatmap": [[0, 1], [1, 0]]}}, "m")
    assert v.label == "ai" and v.heatmap.shape == (2, 2)
    v = PangramImageDetector._normalize({"prediction_short": "Human"}, "m")
    assert v.label == "human"
