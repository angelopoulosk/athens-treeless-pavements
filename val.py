"""Photos for a check by eye in the browser: up to 3 per pavement of val.json, cut to the side of the pavement -> results/val/N-K.jpg.
Panoramas: 130 degrees with the pavement in the middle. Ordinary cameras: the 62% of the photo on the pavement's side."""
import json, os, time
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
from common import xy, bearing, nearest, at
from mly import get, photo
os.makedirs("results/val", exist_ok=True); info = {}
def one(j):
    o, k, id = j; m = get("/" + id, fields="computed_compass_angle,compass_angle,computed_geometry,geometry,is_pano,captured_at"); im = photo(id) if m else None
    if im is None: return
    g = (m.get("computed_geometry") or m["geometry"])["coordinates"]; p = xy(g[1], g[0]); P = [xy(*o["ends"][0]), xy(*o["ends"][1])]
    q = at(P, min(.9, max(.1, nearest(p, P)[1]))); import math; h = math.radians(o["h"]); t = (q[0] + 6 * math.sin(h), q[1] + 6 * math.cos(h))
    rel = (bearing(p, t) - (m.get("computed_compass_angle") or m["compass_angle"]) + 540) % 360 - 180; W, H = im.size
    if m["is_pano"]:
        w = int(W * 130 / 360); x = (int((.5 + rel / 360) % 1 * W) - w // 2) % W; both = Image.new("RGB", (W * 2, H)); both.paste(im, (0, 0)); both.paste(im, (W, 0)); v = both.crop((x, int(H * .22), x + w, int(H * .72)))
    else: v = im.crop((int(W * .38), 0, W, H) if rel > 0 else (0, 0, int(W * .62), H))
    v.thumbnail((760, 620)); v.save(f"results/val/{o['n']}-{k}.jpg", quality=74)
    info.setdefault(o["n"], {})[k] = [time.strftime("%Y-%m", time.gmtime(m["captured_at"] / 1000)), id, round(rel)]
J = [(o, k, id) for o in json.load(open("val.json")) for k, id in enumerate(o["imgs"])]
with ThreadPoolExecutor(6) as ex: list(ex.map(one, J))
json.dump(info, open("results/val/info.json", "w")); print(len(J), "asked", sum(map(len, info.values())), "saved")
