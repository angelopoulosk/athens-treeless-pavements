"""Saves what the model saw on a sample of pavements, trees painted green, for a check by eye."""
import json, random, sys, numpy as np, torch
from PIL import Image, ImageDraw
src = open("detect.py").read(); a = src.index("G, grid = 30"); b = src.index("NAME = "); c = src.index("rows, t0")
exec(src[:src.index("SHARD, SHARDS")]); exec(src[b:c])
imgs = {}
from mly import photo, get
from common import xy, at, bearing, nearest
area = sys.argv[1]; R = [r for r in json.load(open(f"results/{area}/all.json")) if r["trees"] and r["trees"][-1][0] >= .05]
random.seed(3); T = random.sample(R, 24); C = Image.new("RGB", (4 * 480, 6 * 300), "white"); d = ImageDraw.Draw(C)
for n, r in enumerate(T):
    share, i = r["trees"][-1][0], r["trees"][-1][1]
    m = get("/" + i, fields="computed_compass_angle,compass_angle,computed_geometry,geometry,is_pano"); img = photo(i)
    if not m or img is None: continue
    g = (m.get("computed_geometry") or m["geometry"])["coordinates"]; p = xy(g[1], g[0]); h = m.get("computed_compass_angle", m.get("compass_angle"))
    P = [xy(*map(float, q.split(","))) for q in r["k"].split("|")]; _, s = nearest(p, P)
    rel = (bearing(p, at(P, min(.8, max(.2, s)), 6 if r["s"] == "L" else -6)) - h + 540) % 360 - 180
    v = view(img, rel, m.get("is_pano")); x = torch.nn.functional.interpolate(model(**proc(images=v, return_tensors="pt")).logits.detach(), size=v.size[::-1], mode="bilinear", align_corners=False).argmax(1)[0].numpy()
    a_ = np.array(v); k = np.isin(x, TREE); a_[k] = (a_[k] * .5 + np.array([0, 110, 0])).astype(np.uint8); v = Image.fromarray(a_); v.thumbnail((472, 270))
    C.paste(v, (n % 4 * 480, n // 4 * 300 + 18)); d.text((n % 4 * 480 + 4, n // 4 * 300 + 3), f"{n} {r['trees'][-1][3]} {share:.0%} {'pano' if m.get('is_pano') else 'cam'}", fill="black")
C.save("results/look-" + area + ".jpg", quality=82)
