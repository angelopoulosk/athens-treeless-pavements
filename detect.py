"""Step 3: how much tree shows in the photos facing each pavement. Usage: python detect.py SHARD SHARDS -> work/out/N.json
Up to 6 photos spread along the block, April-October and panoramas first, each looking at the pavement. Photos taken at a
corner are not used: they show the trees of the crossing street. Upside-down photos are turned, and a photo too dark to tell a tree
from a wall counts only if a tree shows in it: another one is tried instead. SegFormer-B4 (ADE20K) tells trees and palms from plants and grass. A pavement is left as soon
as one photo shows 5% trees or more, since it can no longer pass."""
import json, math, os, sys, time
import numpy as np, torch
from PIL import Image
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
from common import xy, at, bearing, length, nearest
from mly import photo
SHARD, SHARDS = int(sys.argv[1]), int(sys.argv[2]); os.makedirs("work/out", exist_ok=True)
S = json.load(open("work/sides.json"))[SHARD::SHARDS]
G, grid, DARK = 30, {}, 45
for i in json.load(open("work/images.json")):
    p = xy(i[1], i[2]); grid.setdefault((int(p[0] // G), int(p[1] // G)), []).append((i, p))
NAME = "nvidia/segformer-b4-finetuned-ade-512-512"
proc = SegformerImageProcessor.from_pretrained(NAME); model = SegformerForSemanticSegmentation.from_pretrained(NAME).eval()
TREE = [int(k) for k, v in model.config.id2label.items() if v.lower().split(",")[0] in ("tree", "palm")]; assert TREE
ID = {v.lower().split(",")[0]: int(k) for k, v in model.config.id2label.items()}; SKY, ROAD = ID["sky"], ID["road"]
torch.set_num_threads(os.cpu_count() or 2)
@torch.no_grad()
def tree_share(im):
    logits = model(**proc(images=im, return_tensors="pt")).logits
    up = torch.nn.functional.interpolate(logits, size=im.size[::-1], mode="bilinear", align_corners=False)
    return float(np.isin(up.argmax(1)[0].numpy(), TREE).mean())
@torch.no_grad()
def flipped(im, hint):  # is this ordinary photo upside down? Where the sky and the road are says it better than Mapillary's reconstruction
    c = model(**proc(images=im, return_tensors="pt")).logits.argmax(1)[0].numpy(); h = c.shape[0]
    y = {k: float(np.nonzero(c == v)[0].mean()) / h for k, v in (("sky", SKY), ("road", ROAD)) if (c == v).mean() > .02}
    if len(y) == 2: return y["sky"] > y["road"]
    if "sky" in y and not .4 < y["sky"] < .6: return y["sky"] > .5
    if "road" in y and not .4 < y["road"] < .6: return y["road"] < .5
    return hint < -.3
def dark(v):  # the light of everything but the bright sky
    a = np.asarray(v.convert("L")); a = a[int(len(a) * .15):]; a = a[a < 200]; return a.size > 0 and float(np.median(a)) < DARK
def view(img, rel, pano):
    W, H = img.size
    if pano:  # 150 degrees around the pavement
        w = int(W * 150 / 360); x = (int((.5 + rel / 360) % 1 * W) - w // 2) % W; strip = img.crop((0, int(H * .12), W, int(H * .56)))
        both = Image.new("RGB", (W * 2, strip.height)); both.paste(strip, (0, 0)); both.paste(strip, (W, 0)); v = both.crop((x, 0, x + w, strip.height))
    else:  # an ordinary camera looking along the street: the half towards the pavement
        v = img.crop(((W // 2, 0, W, int(H * .62)) if rel > 0 else (0, 0, W // 2, int(H * .62))))
    return v.resize((700, int(v.height * 700 / v.width))) if v.width > 700 else v
def summer(t): return bool(t) and 4 <= time.gmtime(t / 1000).tm_mon <= 10

rows, t0 = [], time.time()
for n, s in enumerate(S):
    P = [xy(*p) for p in s["g"]]; near, seen = [], set(); L = length(P); edge = min(8, .2 * L) / L
    for x, y in [at(P, q / 20) for q in range(21)]:
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for i, p in grid.get((int(x // G) + a, int(y // G) + b), ()):
                    if i[0] in seen: continue
                    seen.add(i[0]); d, share = nearest(p, P)
                    if d > 12 or not edge <= share <= 1 - edge: continue
                    target = at(P, min(.8, max(.2, share)), 6 if s["s"] == "L" else -6)
                    rel = (bearing(p, target) - i[4] + 540) % 360 - 180
                    if not i[5] and not 15 <= abs(rel) <= 110: continue
                    near.append((share, i, rel))
    used, trees, ndark, nflip = [], [], 0, 0
    for want in (.5, .2, .8, .35, .65, .5, .2, .8, .5, .35, .65, .5):
        left = [z for z in near if z[1][0] not in used]
        if not left or len(trees) >= 6: break
        share, i, rel = min(left, key=lambda z: abs(z[0] - want) + (0 if z[1][5] else .25) + (0 if summer(z[1][3]) else .15))
        used.append(i[0]); img = photo(i[0])
        if img is None: continue
        if not i[5] and flipped(img, i[6]): img = img.rotate(180); nflip += 1
        v = view(img, rel, i[5]); t = round(tree_share(v), 4)
        if t < .05 and dark(v): ndark += 1; continue
        trees.append((t, i[0], round(share, 2), time.strftime("%Y-%m", time.gmtime(i[3] / 1000)) if i[3] else ""))
        if trees[-1][0] >= .05: break
    rows.append({**s, "near": len(near), "dark": ndark, "flipped": nflip, "trees": trees})
    if n % 25 == 0: print(f"{n}/{len(S)} {time.time() - t0:.0f}s", flush=True)
json.dump(rows, open(f"work/out/{SHARD}.json", "w"), ensure_ascii=False)
print("done", len(rows))
