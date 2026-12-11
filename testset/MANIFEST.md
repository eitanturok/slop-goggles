# Test set v0: 5 real-world photos of printed AI ads

All five are photos of AI images **out in the world** (printed signs, window boards, billboards), not the image files themselves. Each one has a source that confirms the AI part, so we know the right answer.

The photos are copyrighted by the outlets that published them, so they're **not committed**. Save each one from its article into this folder under the filename shown (`.gitignore` keeps them out of git).

## Wide: the AI ad is one thing among many

| File | What's in it | Where the AI is | Confirmed by | Source |
|---|---|---|---|---|
| `wide_1_hellofresh_times_square.jpg` | HelloFresh billboard among other Times Square screens | The HelloFresh screen only | Made in Hightouch's AI tool *Ad Studio* for a one-day Times Square activation (June 2026). May mix in real product photos, so expect a partial score. | [AdExchanger](https://www.adexchanger.com/ai/how-hellofresh-brought-ai-creative-to-times-square/), lead photo |
| `wide_2_grind_unwind_storefront.jpg` | Storefront menu board, red graffiti, a parked car, a passer-by | The food photos on the board | Owner said they generated the board with ChatGPT | [PetaPixel](https://petapixel.com/2026/07/22/san-francisco-restaurant-defaced-over-ai-generated-food-photos/), the graffiti photo |
| `wide_3_bodega_window.jpg` | Bodega window covered in posters | The pasted ad (hallucinated text like "RUSTORS"/"POTIORS") | Garbled text is a giveaway; reported as AI | [Futurism](https://futurism.com/artificial-intelligence/nyc-bodegas-ai-slop), the Imgur window photo |

## Close-up: food ad on a sign outside a store

| File | What's in it | Where the AI is | Confirmed by | Source |
|---|---|---|---|---|
| `close_1_freesh_juice_bar.jpg` | "Freesh Juice Bar" ad outside a Brooklyn bodega | The drinks and fruit | CNN (photo: David Mack) | [CNN via KSL](https://ksl.com/article/51619464/appalling-ai-menu-pictures-keep-going-viral-but-what-makes-them-so-revolting), lead photo |
| `close_2_nyc_bakery_menu.jpg` | Menu posted outside a NYC bakery | The food photos | NBC News (photo: Vanessa Leroy) | [NBC New York](https://www.nbcnewyork.com/news/tech/ai-food-images-jump-from-online-to-irl-menus/6542890/), lead photo |

## What "pass" looks like

- **Wide shots:** the heatmap lights up the ad and **only** the ad. Street, people, cars and other billboards stay cold.
- **Close-ups:** high AI score on the food images; the real sign frame, text and storefront stay cold.

## Caveat

These are photos taken by pro photographers and then compressed for the web, so they're cleaner than a glasses camera. Once these pass, re-shoot similar scenes yourself as `own_*.jpg` (see `docs/PHOTO_TEST.md`).

## Status

Not run yet. The free web plan gives 4 image checks a day (5 credits each, 20 credits/day).
