"""Step 2: every Mapillary photo near the candidates (id, position, date, heading, panorama or not) -> work/images.json"""
import json, math, sys
from concurrent.futures import ThreadPoolExecutor
from mly import get, TOKEN
if not TOKEN: sys.exit("The MAPILLARY_TOKEN secret is missing: Settings > Secrets and variables > Actions > New repository secret.")
S = json.load(open("work/sides.json")); STEP = .002
def upright(rot):  # 1: the camera is the right way up, -1: upside down, by Mapillary's own reconstruction (an angle-axis vector, world to camera)
    t = math.sqrt(sum(a * a for a in rot or ())) if rot and len(rot) == 3 else 0
    if t < 1e-9: return 1
    x, y, z = (a / t for a in rot); return round(-(z * y * (1 - math.cos(t)) - x * math.sin(t)), 2)
cells = {(int(la // STEP) + i, int(ln // STEP) + j) for s in S for la, ln in s["g"] for i in (0,) for j in (0,)}
imgs, failed, full = {}, 0, 0
def fetch(la, ln, step):
    global failed, full
    r = get("/images", fields="id,captured_at,computed_compass_angle,compass_angle,computed_geometry,geometry,is_pano,computed_rotation",
            bbox=f"{ln - .0002:.5f},{la - .0002:.5f},{ln + step + .0002:.5f},{la + step + .0002:.5f}", limit=2000)
    if r is None: failed += 1; return
    if len(r.get("data", [])) >= 2000 and step > .0004:  # too many for one answer: ask again in quarters
        full += 1
        for a in (0, step / 2):
            for b in (0, step / 2): fetch(la + a, ln + b, step / 2)
        return
    for i in r.get("data", []):
        c = (i.get("computed_geometry") or i.get("geometry") or {}).get("coordinates"); h = i.get("computed_compass_angle", i.get("compass_angle"))
        if c and h is not None: imgs[i["id"]] = [i["id"], round(c[1], 6), round(c[0], 6), i.get("captured_at") or 0, round(h, 1), int(bool(i.get("is_pano"))), upright(i.get("computed_rotation"))]
with ThreadPoolExecutor(6) as pool: list(pool.map(lambda c: fetch(c[0] * STEP, c[1] * STEP, STEP), sorted(cells)))
json.dump(list(imgs.values()), open("work/images.json", "w"))
print(len(cells), "map squares,", len(imgs), "photos,", full, "squares split,", failed, "failed")
if failed > len(cells) * .1: sys.exit("Too many map squares failed: check the token.")
