# Slop Goggles 🥽

Walk down the street and see a red box around every AI-generated image: billboards, screens, posters. It uses [Pangram Image](https://pangram.com/blog/introducing-pangram-image-1-0) to detect AI imagery and a planar tracker that keeps each box locked on as your head moves.

**Read [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) first**, then [docs/AR_GUIDE.md](docs/AR_GUIDE.md) for how the box stays pinned on real glasses. It covers which glasses can actually do this, what Pangram costs, and what to test before buying hardware.

## Quick start (no glasses, no credits)

```bash
pip install -e ".[dev]"
python tools/synth.py walk.mp4                  # synthetic head-bobbing walk past two billboards
python -m slopgoggles --source walk.mp4 --mock  # offline mock detector, free
pytest
```

## With Pangram

```bash
export PANGRAM_API_KEY=...        # pangram.com → API dashboard → buy credits
export PANGRAM_IMAGE_URL=...      # image endpoint from your dashboard/docs (see REQUIREMENTS §2)
python tools/bench_pangram.py photos/          # measure latency + accuracy on your own photos first
python -m slopgoggles --source 0 --cap 2.00    # webcam / phone camera, $2 hard cap
pip install ultralytics && python -m slopgoggles --source walk.mp4 --yolo --out annotated.mp4
```

## How it works

```
camera ─► PlanarTracker (every frame, ~10 ms) ─────────► overlay
   └► proposer (every 15 frames) ─► new quad ─► rectify ─► Pangram Flash ($0.05) ─► unsure? ─► Image 1.0 ($0.25)
                                                       (background thread · cached · budget-capped)
```

| File | What |
|---|---|
| `slopgoggles/proposals.py` | Where might ads be? Contours, YOLO-World, or a Pangram heatmap |
| `slopgoggles/tracker.py` | Optical flow + RANSAC homography per billboard, so boxes stick |
| `slopgoggles/pipeline.py` | Decides when a call is worth paying for; async worker |
| `slopgoggles/detector.py` | Pangram client (**verify the endpoint, see the docstring**) + mock |
| `slopgoggles/budget.py` | Hard $ and calls-per-minute caps |
| `tools/bench_pangram.py` | Measure real latency and accuracy on photos of screens |
| `tools/highlight.py` | One photo in → AI region boxed + tinted, rest marked "not AI" ([example](docs/img/highlight_example.jpg)) |

## Roadmap

- [ ] Run the 5-photo test set ([testset/MANIFEST.md](testset/MANIFEST.md))
- [ ] Step 0: shoot and run the 20-photo test ([docs/PHOTO_TEST.md](docs/PHOTO_TEST.md))
- [ ] Confirm the image API schema and fix `PangramImageDetector._post/_normalize`
- [ ] Record a real walk, tune YOLO-World prompts and thresholds
- [ ] Pick hardware: Spectacles dev kit / Quest 3 / Ray-Ban Meta
- [ ] Port to device (Lens Studio TS or Unity), world-anchored boxes
- [ ] Heatmap glow instead of rectangles for non-rectangular AI content
