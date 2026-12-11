# Slop Goggles: what this project actually needs

*Researched December 2026. Prices and API details change, so check the linked sources before you buy anything.*

## TL;DR

| Question | Answer |
|---|---|
| Does Pangram have an image model? | Yes. **Image 1.0** ($0.25/image, returns a heatmap of *where* the AI is) and **Image Flash 1.0** ($0.05/image, the faster model behind their frame-by-frame video detection). Both launched Nov 4, 2026, and both are available through the API. |
| Is it real time? | **No, and it doesn't need to be.** At 30 fps, Flash would cost about $90 a minute. Pangram doesn't publish latency, and its documented API works by submitting a task and polling for the result, so expect hundreds of ms to seconds. The design here tracks locally on every frame and calls Pangram only when a *new* billboard (or a new ad on a screen) appears. |
| Can I start without glasses? | Yes. The code runs on a laptop with a webcam, a phone camera or recorded video. Build and tune everything there first. |
| Which glasses? | It depends on what you want the box to look like. See *Hardware*. Short version: **Snap Specs** are the only consumer see-through glasses that can draw a box locked onto a building. **Quest 3/3S** is the cheap, well-documented way to do it, but it's a headset. **Meta Ray-Ban Display** can't draw a box around a billboard. |
| Biggest unknown | Whether Pangram's accuracy holds on **camera photos of LED billboards** (moiré, glare, blown highlights) as well as on clean image files. Test this first, for free (see *Step 0*). |

---

## 1. The pipeline (what's in this repo)

```
camera ─► tracker (every frame, ~10 ms on a laptop CPU) ─────────────► overlay
   │            ▲
   └► proposer (every ~0.5 s: "where are the billboards/screens?")
                │
   new or changed quad ─► perspective-rectify ─► Pangram Flash ─► uncertain? ─► Pangram Image 1.0
                                      (background thread, budget-capped)
```

1. **Propose:** find candidate flat rectangles (billboards, screens, posters).
   - `RectangleProposer`: classic contour finding, with no dependencies. Good for development, too weak for Times Square.
   - `YoloWorldProposer`: an open-vocabulary detector prompted with "billboard / advertisement / digital screen / poster". Install with `pip install ultralytics`.
   - `HeatmapProposer`: sends a whole frame to Image 1.0 ($0.25) and turns its heatmap into regions. This catches AI content that isn't a neat rectangle, such as a mural. Use it sparingly.
2. **Track:** a billboard is a plane, so one homography describes exactly how it moves in the image as your head moves. We follow feature points with Lucas-Kanade optical flow, fit a RANSAC homography and warp the quad. On the synthetic head-bob/roll/zoom test the corners stay within **2 px over 3 seconds** while the billboard is in view. This is the answer to "the box should stay on it when I move my head".
3. **Classify once, not every frame:** each track is rectified to a face-on 512×512 crop and sent to Flash. A score between 0.2 and 0.8 escalates to Image 1.0. Verdicts are cached by perceptual hash, so a looping ad is free the second time. A screen is reclassified when its content hash changes (a new ad came up) or after 30 s.
4. **Budget:** a hard session cap (default $5) and a calls-per-minute cap (default 20). The synthetic two-billboard walk costs about $0.10–0.35 in total, not $90/min.

## 2. Pangram: what you need

- **Account and credits:** the API is pay as you go. You buy prepaid credits ($5–$2,000) in the API dashboard. The pricing page says the $20/mo Individual plan includes $10/mo of API credit and Professional includes $200/mo. One of Pangram's help-center articles says API access isn't included in those plans, so check your dashboard before you count on it. Pangram also grants **free API credits for noncommercial research**, and this project is a good candidate, so ask.
- **Image endpoint: not in the public docs yet.** `docs.pangram.com` only documents the text, file and plagiarism endpoints. The image and video API exists (it's priced, and the Nov 2026 launch says the API supports images and video), but its URL and response schema aren't published. `PangramImageDetector` keeps every guess in two functions (`_post`, `_normalize`). Once you get the real spec from the dashboard or `support@pangram.com`, set `PANGRAM_IMAGE_URL` and fix those two functions. `GET /models` lists the model names your key can use.
- **Minimum size:** 256×256 px. Below 512 px results come with a reduced-confidence warning. Rule of thumb: on a 1280-px-wide camera, **the billboard has to fill about 20% of the frame width** before it's worth a call. The overlay shows "closer" until then.
- **Latency:** unpublished. Run `tools/bench_pangram.py` on ~10 photos to measure it. The pipeline is asynchronous, so latency decides how long a box stays grey ("checking…") before it turns red. It doesn't affect frame rate.

### Cost model

| Strategy | Calls | Cost |
|---|---|---|
| Every frame, 30 fps, Flash | 1,800/min | ~$90/min |
| 1 frame/sec, Flash | 60/min | $3/min, $180/hr |
| **Track-then-classify (this repo)**, busy street, ~10 new screens or ads/min | ~10/min + a few escalations | **~$0.50–1/min, $30–60/hr** |
| Same, with the cache warm (looping ads) | fewer | less |

A 20-minute Times Square walk for a demo video costs roughly **$10–20** in credits.

## 3. Hardware

What you need from the device: (a) **your own code can read camera frames** and send them to the internet, (b) it can **draw** something, and (c) ideally it knows **head pose** so the box stays put in the world.

| Device | Camera access | Can it draw a box *around* the billboard? | Notes |
|---|---|---|---|
| **Snap Specs** (consumer, $2,195, shipping fall 2026 in the US, UK and France) / **Spectacles dev kit** ($99/mo) | Yes. `CameraModule` streams frames into a Lens. | **Yes.** True see-through AR with world tracking, ~51° FOV on Specs. | Apps are sandboxed Lenses in TypeScript (Lens Studio), so the pipeline has to be ported. Sending camera frames to an outside backend needs Snap's *Transparent Permission* (or experimental permissions during development). This is the closest thing to the product you're imagining. |
| **Meta Quest 3 / 3S** | Yes. Passthrough Camera API, up to 1728×1728, Unity/Unreal/native/Spatial SDK. | **Yes**, on top of video passthrough. | Meta's own Unity sample already does camera → detector → 3D markers placed by depth raycast and held with spatial anchors, which is this exact architecture. You'd swap their YOLO for our proposer and Pangram. It's a headset, not glasses, so it's fine for a demo video and awkward for a casual walk. The cheapest way to get the real effect. |
| **Meta Ray-Ban Display** | Yes, via the Wearables Device Access Toolkit (DAT). Frames stream to *your phone app* at 360×640, 504×896 or 720×1280. | **No.** The display is a small 600×600 monocular HUD, not aligned with the world. | You can show "AI ad ahead, left" plus a thumbnail with the box drawn on it. Publishing to the public is limited to select partners, which doesn't matter for personal use. |
| **Ray-Ban Meta / Oakley Meta** (no display) | Yes, via DAT to your phone. | No display. Use the phone screen or an audio cue. | Cheapest glasses camera. |
| **Your phone** | Yes | Yes, on the phone screen | **Start here.** It costs nothing and runs this exact Python pipeline over Continuity Camera / DroidCam, or a native port later. |

### How "stays on when I move my head" works per device

- **Snap Specs / Quest 3:** the OS already tracks your head at the display refresh rate. Detect a billboard once in 2D, lift it into 3D (depth raycast or plane hit test), and place a world-anchored quad there. From then on the OS keeps it glued in place, and our 2D tracker is only used to re-detect and refine. This is the most solid result possible.
- **Phone, Ray-Ban Meta, recorded video:** you only get 2D frames, so `PlanarTracker` does the job in image space.

## 4. Recommended plan

**Step 0: de-risk accuracy, free, about 1 hour.** Take ~20 phone photos of billboards in Times Square: ones you're confident are AI and ones you know are real photos. Upload them to the Pangram web dashboard (the free tier includes a few image scans a day) or run `tools/bench_pangram.py`. If it can't tell them apart through a camera, nothing else matters. Pangram's own launch materials use AI ads on billboards and murals inside real photos as examples, which is a good sign, but test it yourself.

**Step 1: laptop or phone prototype (this repo).** Record a walk with your phone, run `python -m slopgoggles --source walk.mp4 --yolo --out annotated.mp4`, and tune the proposer, thresholds and budget. Measure latency and cost per minute.

**Step 2: pick hardware based on Step 1.**
- Want the real see-through glasses experience: **Spectacles dev kit** ($99/mo, no big up-front cost) to build, then Specs. Port `pipeline.py` logic to a Lens (TypeScript), and send the crops to Pangram through Snap's remote service.
- Want the effect on video quickly and cheaply: **Quest 3/3S** + Meta's Passthrough Camera Unity sample.
- Want normal-looking glasses and can live without boxes in the world: **Ray-Ban Meta (Display)** + a phone app using DAT and this pipeline, with the HUD showing a thumbnail.

**Step 3: polish.** World-anchored boxes, the heatmap shown as a glow instead of a rectangle, a running "% of what you saw today was AI" counter, and recording for the demo video.

## 5. Things that will bite

- **Screens are photos of photos.** LED pixel grids, rolling-shutter banding and auto-exposure clipping are all artifacts the detector never saw in clean files. Shoot at dusk, lock exposure if the device allows it, and rectify crops (already done).
- **Video billboards change every few seconds.** That's why reclassification is triggered by a content hash. Lower `content_change_bits` if new ads get missed.
- **A thumbs-up is not proof.** Even 99%+ accuracy produces false accusations across thousands of ads. Show the confidence, and consider showing only high-confidence AI.
- **Privacy:** frames that contain bystanders leave the device. Crop to the billboard before uploading (the pipeline only ever sends rectified billboard crops, never whole frames, except with `HeatmapProposer`).

## Sources

- Pangram Image 1.0 / Flash launch: https://pangram.com/blog/introducing-pangram-image-1-0
- Pangram API pricing: https://www.pangram.com/pricing?category=developers and https://pangram.com/solutions/api
- Pangram API reference (text only, as of Dec 2026): https://docs.pangram.com/api-reference/introduction
- Meta Wearables Device Access Toolkit: https://wearables.developer.meta.com/docs/develop/dat/build-overview/
- Meta Quest Passthrough Camera API: https://developers.meta.com/vr/documentation/android-apps/spatial-sdk/spatial-sdk-pca-overview and the object-detection sample https://developers.meta.com/vr/documentation/unity/unity-sample-camera-object-detection
- Snap Spectacles CameraModule: https://developers.snap.com/spectacles/about-spectacles-features/apis/camera-module
- Snap Specs consumer launch: https://thenextweb.com/news/snap-specs-ar-glasses-2195-consumer-launch-augmented-reality
