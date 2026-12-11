# Test set v0

Two parts:

1. **Stills (5):** printed AI food imagery sitting in a real scene, not standalone AI images and not text-heavy.
2. **Moving frames (5):** sharp-to-blurry frames from moving Times Square footage, where every ad is known to be real.

None of the image files are committed (copyright and license terms). This file says where each one comes from, and `.gitignore` keeps the files local.

## 1. Stills: printed AI imagery in the real world

Save each from its article under the filename shown.

### Wide: the AI image is one thing in a bigger scene

| File | Scene | Where the AI is | Confirmed by | Source |
|---|---|---|---|---|
| `wide_1_restaurant_mural.jpg` | Restaurant interior | The wall mural | Pangram's own launch example. **Sanity check only:** it should pass, since they picked it. | [TNW](https://thenextweb.com/news/pangram-image-1-0-flash-ai-image-video-detection), left panel of the lead image |
| `wide_2_grind_unwind_storefront.jpg` | Storefront, red graffiti, parked car, passer-by | Food photos on the window board | Owners said they made it with ChatGPT | [PetaPixel](https://petapixel.com/2026/07/22/san-francisco-restaurant-defaced-over-ai-generated-food-photos/), graffiti photo |
| `wide_3_mecca_fried_chicken.jpg` | Two people posing in front of a billboard | The fried chicken platter on the billboard | Reported as AI by BuzzFeed (not confirmed by the owner) | [BuzzFeed](https://www.buzzfeed.com/daves4/biggest-restaurant-red-flag-2026), item 1 |

### Close-up: printed food ad outside a store

| File | Scene | Where the AI is | Confirmed by | Source |
|---|---|---|---|---|
| `close_1_freesh_juice_bar.jpg` | Ad outside a Brooklyn bodega | Drinks and fruit | CNN (photo: David Mack) | [CNN via KSL](https://ksl.com/article/51619464/appalling-ai-menu-pictures-keep-going-viral-but-what-makes-them-so-revolting), lead photo |
| `close_2_chitown_deli_board.jpg` | Sandwich board outside a Chicago deli | The sandwiches | Deli manager confirmed to Business Insider | [Business Insider](https://www.businessinsider.com/menus-are-getting-ai-sloppified-and-the-images-are-terrifying-2026-8), photo by Chris Murphy |

**Pass:** the heatmap lights up the printed food/mural only. People, cars, graffiti, the sign frame and the storefront stay cold.

## 2. Moving frames: blur and noise, all real

Built by `python tools/grab_frames.py` from free Mixkit stock clips (`moving_<clip>_f<frame>.jpg`). The footage predates AI image generators, so **every ad in it is real**. The point is to see whether blur, glare and night noise cause false alarms.

| File | What | Sharpness |
|---|---|---|
| `moving_24516_f0506.jpg` | Night, dozens of billboards, sharp | high |
| `moving_24516_f0114.jpg` | Night, turning, light blur | medium |
| `moving_24516_f0460.jpg` | Night, heavy motion blur on screens | low |
| `moving_22938_f0090.jpg` | Dusk, Broadway billboards, sharp | medium-high |
| `moving_22938_f0696.jpg` | Dusk, streaky hyperlapse blur | very low |

**Pass:** no AI flagged anywhere, at any blur level.

Caveat: these clips are fast hyperlapse/driving shots, so the blur is streakier than a walking head. For a true walking test, record your own walk (`own_*.mp4`/`own_*.jpg` are allowed in git).

## Status

Nothing has been run through Pangram yet. The free web plan gives 4 image checks a day.
