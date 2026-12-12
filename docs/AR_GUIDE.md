# AR for Slop Goggles: how to pin an "AI detected" box to the world

*For someone who has never written AR software. Researched December 2026.*

## The one idea that makes this easy

You don't keep the box in place. **The glasses do.**

Every AR device already tracks your head position and rotation (its "pose") many times a second. If you place a virtual object at a fixed spot **in the world** (say, 12 m ahead and 4 m up, on the billboard), the device redraws it every frame from your current point of view, so it looks pinned to the billboard while you turn your head. This is called **world-locked** content. It's the default behaviour of every AR engine.

So the whole job becomes:

1. Find **where in 3D** the AI image is, **once**.
2. Put a box + "AI detected" bubble there.
3. Let the device handle head movement.

The 2D tracker already in this repo (`slopgoggles/tracker.py`) does the head-movement work by hand, for when there's only a flat video (phone, recorded footage). On real AR glasses you mostly don't need it.

## The three coordinate spaces

| Space | Units | Example |
|---|---|---|
| **Image** | pixels in one camera frame | "box from (410, 120) to (690, 380)" |
| **Camera** | metres, relative to the camera at the moment that frame was taken | "3.1 m ahead, 0.4 m left" |
| **World** | metres, relative to a fixed origin the device chose when the app started | "x=2.0, y=1.5, z=-8.3" |

Going from a 2D box to a pinned 3D box means walking down that table:

```
pixel (u,v) ──camera intrinsics──► ray from the camera
ray + depth at that pixel ─────────► 3D point in camera space
camera pose at capture time ───────► 3D point in world space   ← put the box here
```

- **Intrinsics:** the camera's focal length and centre, which turn a pixel into a direction. Every SDK gives you these, or a helper that does the conversion.
- **Depth:** how far away that pixel is. You get it from the device's depth sensor or depth estimate, or by **raycasting** against the room mesh the device builds. Without depth you only know the direction, not the distance.
- **Pose at capture time:** where the camera was when the frame was taken.

## The trap: the answer arrives late

Pangram takes hundreds of milliseconds to seconds to reply. By then your head has moved. If you convert the box using where the camera is **now**, the box lands in the wrong place.

The fix: **when you capture a frame, also save the camera pose and depth from that same instant.** When Pangram answers, convert using the saved pose and depth. Snap ships a sample built around this exact problem (see below).

```
t=0.00 s  capture frame  + save pose₀ + save depth₀ ──► send crop to Pangram
t=0.00–1.2 s  user keeps walking, head turns (doesn't matter)
t=1.20 s  Pangram: "AI, 94%, box (410,120)-(690,380)"
          unproject box corners with depth₀ + pose₀ ──► world-space rectangle
          spawn "AI detected" box there. The device keeps it pinned from now on.
```

## How the box itself is drawn

- **See-through glasses (Snap Specs):** the display adds light on top of the real world, and black pixels are transparent. You draw a red rectangle outline and a small label. Thin bright lines read best, and you can't darken anything.
- **Passthrough headsets (Quest 3):** you see the world through cameras, and the app draws on top of that video.
- **The box:** unproject all four corners of the 2D box to get a real rectangle lying on the billboard. Or unproject only the centre and size a flat frame to match. Four corners look better on angled signs.
- **The bubble:** a small panel above the box's top edge that always turns to face you ("billboarding," a standard 3D trick). It shows *AI detected · 94%*. Keep it at least a few cm in apparent size, or it won't be readable at distance.
- **Occlusion:** if someone walks in front of the sign, should the box hide behind them? With the depth/occlusion feature on, yes. Start without it.

## "Keep this in memory": remembering what's been flagged

Keep a small list of detections in the app (a **registry**):

```
Detection {
  id
  worldCenter, worldCorners[4]   # where it is
  verdict: ai | human, score     # what Pangram said
  contentHash                    # perceptual hash of the crop (digital screens change ads)
  firstSeen, lastChecked
  anchor                         # optional: spatial anchor handle, see below
}
```

Rules:
- **Don't re-check what you've already checked.** Before sending a crop to Pangram, unproject its centre and look for an existing detection within ~1 m. If one exists and its content hash matches, reuse the verdict for free. This is where most of the cost saving comes from.
- **Re-check digital screens** when the content hash changes (a new ad came up) or after ~30 s. This logic already exists in `slopgoggles/pipeline.py`.
- **Forget** detections you haven't seen for a while, so the list doesn't grow forever.

**Spatial anchors** are the device's own way to remember a real-world spot. You create one at the detection's position, and the device keeps it accurate as its map of the room improves, which reduces drift over long walks. Both Snap and Meta can **save anchors across sessions**, so a flagged sign could still be flagged tomorrow. This is a nice extra, not needed for v1.

## Which platform to use

| | **Meta Quest 3 / 3S** | **Snap Specs / Spectacles** | **Android XR glasses** | **Meta Ray-Ban Display** |
|---|---|---|---|---|
| What it is | Passthrough headset | True see-through AR glasses | Upcoming glasses + headsets | Glasses with a small HUD |
| Language / tool | C# in **Unity** | TypeScript in **Lens Studio** | Kotlin + Jetpack XR | Phone app + DAT SDK |
| Camera frames to your code | Yes (Passthrough Camera API) | Yes (Camera Module) | Glasses APIs still in developer preview | Yes, streamed to the phone |
| 2D→3D help | MRUK `EnvironmentRaycast` against live depth | `DepthModule` frames with timestamp and pose | ARCore for Jetpack XR depth + hit test (preview) | None |
| World-locked box | Yes | Yes | Yes (headsets/wired glasses) | **No.** The HUD isn't aligned with the world |
| Spatial anchors | Yes, persist across sessions | Yes, persist across sessions | Preview | No |
| Sample that's 80% of this project | **Multi Object Detection**: camera → YOLO → 3D markers via depth raycast + anchors | **Depth Cache**: caches depth for pixel→3D projection with cloud vision models | none yet | none |
| Catch | It's a headset | Camera + open internet together is an experimental permission: fine for your own device, not publishable as-is | Not ready | Can't draw around things |

### Recommendation

1. **Learn on Quest 3 + Unity.** Clone Meta's `Unity-PassthroughCameraApiSamples` and open **MultiObjectDetection**. It already captures camera frames, detects objects, raycasts them into 3D and drops anchored markers. Swap its on-device YOLO step for "rectangle proposer + Pangram call" and its marker for a red frame + label. Unity has the most tutorials, and you can test over Quest Link from your PC.
2. **Then move to Snap Specs** for the real walk-around-Times-Square version. Start from Snap's **Depth Cache** sample, which solves the "answer arrives late" problem for cloud vision models. Your code would send crops to Pangram instead of Gemini.
3. **Skip Ray-Ban Display for boxes.** Use it only for a "heads up: AI ad to your left" notification.

### The Snap permission catch

On Spectacles, using the camera normally turns off open internet access for that Lens, to protect bystanders' privacy. Snap allows camera + AI only through its built-in OpenAI/Gemini integrations. Calling Pangram means using **extended (experimental) permissions**, which work on your own device for development but can't be published to the Lens store. For a personal demo that's fine. Check Snap's current permission docs before you start, because these rules change often.

## Reuse, don't rebuild

Almost every piece exists already. The only parts that are truly ours: **the Pangram call, the budget, and the detection registry.**

| Piece | Reuse this | License / catch |
|---|---|---|
| Quest camera → 2D detections → 3D anchored markers | **[oculus-samples/Unity-PassthroughCameraApiSamples](https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples)**, `MultiObjectDetection` scene | Oculus SDK License (commercial use generally OK); some files MIT |
| Quest camera → cloud vision model, WebRTC streaming, QR tracking | **[xrdevrob/QuestCameraKit](https://github.com/xrdevrob/QuestCameraKit)** (includes an OpenAI-vision sample, the same shape as a Pangram call) | Check repo license |
| Lightweight Quest camera access package | **[Uralstech/UXR.QuestCamera](https://github.com/Uralstech/UXR.QuestCamera)** | Apache 2.0 |
| Specs: cloud vision result → 3D point, late-answer safe | **[Snapchat/Spectacles-Sample](https://github.com/Snapchat/Spectacles-Sample)**, `Depth Cache` | Snap sample terms |
| Specs: remember spots across sessions | same repo, `Spatial Persistence` | Snap sample terms |
| "Where are the signs?" (open-vocabulary detector) | **Grounding DINO** or **OWLv2** (Apache 2.0) on a laptop/server; **YOLO-World** for speed | YOLO-World via Ultralytics is **AGPL-3.0**: fine for this open-source repo, a problem if this ever goes closed-source |
| On-headset small detector | Unity Inference Engine (Sentis) + YOLO, already in Meta's sample | Model licenses vary |
| 2D tracking, perspective fixes, hashing | **OpenCV** (already used here) | Apache 2.0 |

### Setup that reuses the most code: thin headset, laptop brain

```
Quest / Specs                               Laptop (this repo, Python)
─────────────                               ──────────────────────────
camera frame + pose + frame id ──WebRTC/WebSocket──► proposer (Grounding DINO / YOLO-World)
                                                     → registry check → Pangram → budget
store pose₀ by frame id                              
                ◄──── {frame id, 2D box, verdict} ────
unproject box with pose₀ + depth → world box
spawn "AI detected" (anchored)
```

- The headset app stays tiny: Meta's sample + QuestCameraKit's streaming + a box prefab.
- All the logic we've already written (`pipeline.py`, `budget.py`, `detector.py`) keeps running in Python, unchanged, and is easy to debug.
- Cost: needs Wi-Fi or tethering to the laptop (a phone hotspot works for Times Square). Later, move the logic onto the device if it matters.
- On Specs the same split works, but sending camera frames off the glasses is the experimental permission mentioned above.

## What the code looks like (sketch)

*Pseudocode, close to real API names but not copy-paste ready.*

**Unity / Quest:**

```csharp
// on a timer, not every frame
var frame = cameraAccess.GetTexture();                    // passthrough camera image
var pose  = cameraAccess.GetCameraPose();                  // save pose at capture time
foreach (var quad in proposer.Find(frame)) {
    var crop = Rectify(frame, quad);
    if (registry.AlreadyChecked(quad, pose)) continue;     // free reuse
    StartCoroutine(Pangram.Classify(crop, verdict => {
        if (verdict.score < 0.8f) return;
        Vector3[] world = quad.corners.Select(c =>
            Raycast(pose.ViewportPointToRay(c))).ToArray(); // saved pose + live depth mesh
        var box = Instantiate(aiBoxPrefab);                 // red frame + "AI detected" label
        box.Fit(world);
        box.AddComponent<OVRSpatialAnchor>();               // pin it
        registry.Add(world, verdict, crop.Hash());
    }));
}
```

**Lens Studio / Specs:**

```ts
// capture: keep the depth frame (it carries pose + timestamp) next to the crop
const depth = latestDepthFrame;                 // DepthFrameData
const crop = rectify(cameraFrame, quad);
const verdict = await pangram(crop);            // needs extended permissions
if (verdict.score > 0.8) {
  const corners = quad.corners.map(px => {
    const d = depth.sample(px);                                 // metres at that pixel
    const pDevice = depth.deviceCamera.unproject(px, d);        // camera space
    return depth.toWorldTrackingOriginFromDeviceRef.multiplyPoint(pDevice); // world
  });
  spawnAiBox(corners, `AI detected · ${Math.round(verdict.score * 100)}%`);
}
```

## Build order

0. Fork Meta's `Unity-PassthroughCameraApiSamples` rather than starting a blank Unity project.
1. Quest 3: run the MultiObjectDetection sample unchanged.
2. Replace the marker with a red frame + "AI detected" label that faces you.
3. Replace YOLO with: a rectangle/sign detector + a fake "everything is AI" answer delayed by 1 s. Check that boxes still land right when the answer is late (saved pose!).
4. Plug in the real Pangram call + budget logic from `slopgoggles/pipeline.py` (port to C#, or run it on your laptop and have the headset send it crops).
5. Add the registry: reuse verdicts, recheck changing screens.
6. Port to Specs with the Depth Cache sample.

## Glossary

- **Pose:** position + rotation of the head or camera.
- **6DoF:** tracks both position and rotation (6 degrees of freedom), which is required for world-locking.
- **World-locked / head-locked:** pinned to the world vs. stuck to your view, like a HUD.
- **Unproject:** pixel + depth → 3D point.
- **Raycast / hit test:** shoot a ray into the device's model of the room and see where it hits.
- **Spatial anchor:** a device-managed pin on a real-world location, optionally saved across sessions.
- **Passthrough:** seeing the real world through cameras on a headset display.

## Sources

- Meta, Multi Object Detection sample: https://developers.meta.com/horizon/documentation/unity/unity-sample-camera-object-detection
- Meta, Passthrough Camera API samples (Unity): https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples
- Meta, CameraToWorld sample: https://developers.meta.com/horizon/documentation/unity/unity-sample-camera-to-world
- Meta, spatial anchors: https://developers.meta.com/horizon/documentation/unreal/unreal-spatial-anchors
- Snap, Depth Module: https://developers.snap.com/spectacles/about-spectacles-features/apis/depth-module
- Snap, DepthFrameData API: https://developers.snap.com/lens-studio/api/lens-scripting/classes/Built-In.DepthFrameData
- Snap, Spatial Anchors: https://developers.snap.com/spectacles/about-spectacles-features/apis/spatial-anchors
- Snap, Spectacles samples (Depth Cache, Spatial Persistence): https://developers.snap.com/spectacles/about-spectacles-features/samples
- Android XR SDK Developer Preview 4: https://android-developers.googleblog.com/2026/05/android-xr-sdk-developer-preview-4-updates.html
- Snap Specs shipping: https://newsroom.snap.com/specs-start-shipping-today
