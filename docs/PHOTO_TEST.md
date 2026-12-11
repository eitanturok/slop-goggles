# Step 0: the 20-photo test

Goal: find out whether Pangram can spot AI imagery **through a phone camera**, and whether the heatmap lands on the right thing (the sign) and nowhere else (the street, the people, the real photo ad next to it).

## Shot list (20 photos)

Name each file with its ground truth so results can be scored: `ai_…`, `real_…` or `unsure_…`.

| # | What | Why |
|---|---|---|
| 1–8 | **AI food menus/signs** in bodega, deli and café windows (glossy food, repeating "trypophobia" textures, garbled text). Midtown and around Times Square have plenty. | The obvious-AI positives |
| 9–10 | Two of the above again, from **across the street** (the sign is ~1/5 of the frame) | Does it still work small, and does the heatmap stay on the sign? |
| 11–12 | Two of the above at a **steep angle** | Perspective and glare |
| 13–16 | **Real photo ads:** chain restaurants with real food photography, movie posters, a phone ad | Must come back *not AI* (false positives) |
| 17–18 | **Times Square LED screens**, one at dusk and one at night | Screen moiré and blown highlights |
| 19 | One frame with **an AI sign and a real ad side by side** | The money shot: one box, the rest clean |
| 20 | A plain street scene, no ads | Baseline: should be clean |

Tips: tap to focus on the sign, don't zoom digitally, and turn off Live Photo/HDR effects if you can. Shoot JPEG, or convert HEIC to JPG before running.

## Run it

```bash
python tools/highlight.py photos/ --out highlighted/   # Image 1.0, $0.25/photo, ~$5 for all 20
python tools/bench_pangram.py photos/                  # scores + latency table
```

Free alternative while waiting on API credits: upload the photos one at a time to the Pangram web dashboard (the free plan includes a few image checks a day).
