"""All tunables in one place. Override with env vars or CLI flags."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class PangramConfig:
    api_key: str = field(default_factory=lambda: os.environ.get("PANGRAM_API_KEY", ""))
    # The public docs (docs.pangram.com) only document the *text* endpoints as of Dec 2026.
    # The image/video API exists (priced on pangram.com/solutions/api) but its endpoint and
    # schema aren't in the public reference. Set this once you have it from your API dashboard.
    image_url: str = field(default_factory=lambda: os.environ.get("PANGRAM_IMAGE_URL", ""))
    # Model selectors. GET /models with your key lists the real names.
    fast_model: str = field(default_factory=lambda: os.environ.get("PANGRAM_FAST_MODEL", "image-flash-1.0"))
    full_model: str = field(default_factory=lambda: os.environ.get("PANGRAM_FULL_MODEL", "image-1.0"))
    timeout_s: float = 15.0
    poll_interval_s: float = 0.25


@dataclass
class CostConfig:
    # Published API rates (pangram.com/pricing, Dec 2026).
    fast_usd: float = 0.05   # Image Flash 1.0, per image
    full_usd: float = 0.25   # Image 1.0, per image
    session_cap_usd: float = float(os.environ.get("SLOP_SESSION_CAP_USD", "5.00"))
    max_calls_per_minute: int = int(os.environ.get("SLOP_MAX_CPM", "20"))


@dataclass
class TrackingConfig:
    propose_every_n_frames: int = 15     # how often to look for new candidate regions
    max_features_per_track: int = 120
    min_inliers: int = 12                # below this the homography is not trusted
    max_lost_frames: int = 20            # coast this long before dropping a track
    reseed_every_n_frames: int = 30      # refresh feature points inside the quad
    iou_match: float = 0.3               # proposal <-> track association
    min_area_frac: float = 0.01          # ignore candidates smaller than 1% of frame


@dataclass
class ClassifyConfig:
    # Pangram Image 1.0 accepts >=256px; below 512px results carry a reduced-confidence note.
    min_side_px: int = 256
    rectified_size: tuple[int, int] = (512, 512)
    ai_threshold: float = 0.80           # Flash score above this -> AI
    human_threshold: float = 0.20        # Flash score below this -> human
    escalate_uncertain: bool = True      # between thresholds -> re-check with Image 1.0
    # Digital billboards rotate ads. If the rectified crop's perceptual hash moves this far,
    # treat it as new content and classify again.
    content_change_bits: int = 14
    recheck_after_s: float = 30.0


@dataclass
class Config:
    pangram: PangramConfig = field(default_factory=PangramConfig)
    cost: CostConfig = field(default_factory=CostConfig)
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    classify: ClassifyConfig = field(default_factory=ClassifyConfig)
