"""Step 0, only for councils outside the Municipality of Athens: the street network and the tree canopy.
Usage: python streets.py AREA  (a council id of data/councils.json, or 1-7 to compare with data/streets-N.json)
Needs attica.osm.pbf (OpenStreetMap) and chm/*.tif (Meta / WRI canopy height, 1 m).
Writes work/streets-AREA.json, in the format of data/streets-N.json, and work/canopy-AREA.npz (where the canopy is 3 m or higher)."""
import glob, json, math, os, sys
import numpy as np, osmium, rasterio, shapely
from rasterio.windows import from_bounds
from common import MX, MY
LIMIT = float(os.environ.get("CANOPY_M", 3)); AREA = sys.argv[1]; os.makedirs("work", exist_ok=True)
def rings(poly): return [[(r[i], r[i + 1]) for i in range(0, len(r) - 1, 2)] for r in poly]
if AREA.isdigit():
    p = next(a for a in json.load(open("data/areas.json")) if a["id"] == int(AREA))["p"]; P = [[p]]
else: P = next(c for c in json.load(open("data/councils.json")) if c["id"] == AREA)["p"]
shape = shapely.make_valid(shapely.MultiPolygon([shapely.Polygon(r[0], r[1:]) for r in map(rings, P)])); shapely.prepare(shape)
w, s, e, n = shape.bounds; lat0, lon0 = round(s, 5), round(w, 5)
CLASS = dict(trunk=0, primary=0, secondary=1, tertiary=1, residential=2, unclassified=2, living_street=3, pedestrian=3)

class Ways(osmium.SimpleHandler):
    def __init__(self): super().__init__(); self.out = []
    def way(self, o):
        t = o.tags; c = CLASS.get(t.get("highway"))
        if c is None or t.get("access") in ("private", "no") or t.get("tunnel", "no") != "no" or t.get("bridge", "no") != "no" or t.get("area") == "yes": return
        pts = [(x.ref, x.location.lon, x.location.lat) for x in o.nodes if x.location.valid()]
        if len(pts) < 2: return
        no = ("no", "none", "separate"); sw = t.get("sidewalk", "")
        left = sw not in ("no", "none", "right") and t.get("sidewalk:left") not in ("no", "none")
        right = sw not in ("no", "none", "left") and t.get("sidewalk:right") not in ("no", "none")
        way = t.get("oneway"); one = 1 if way in ("yes", "1", "true") else -1 if way == "-1" else 0
        self.out.append(dict(name=t.get("name") or "", c=c, pts=pts, left=left, right=right, one=one))
H = Ways(); H.apply_file("attica.osm.pbf", locations=True, idx="flex_mem")
near = shapely.box(w - .002, s - .002, e + .002, n + .002)
W = [x for x in H.out if any(w - .002 < p[1] < e + .002 and s - .002 < p[2] < n + .002 for p in x["pts"])]

# the inner side of a street with two separate carriageways has no pavement
G, grid = 40, {}
def m(p): return (p[1] * MX, p[2] * MY)
for x in W:
    if x["one"] and x["c"] <= 1:
        for a, b in zip(x["pts"], x["pts"][1:]):
            a, b = (m(a), m(b)) if x["one"] == 1 else (m(b), m(a)); l = math.dist(a, b)
            if l < 1: continue
            u = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
            for k in range(int(l // 15) + 1):
                q = (a[0] + u[0] * min(l, k * 15 + 7), a[1] + u[1] * min(l, k * 15 + 7)); grid.setdefault((int(q[0] // G), int(q[1] // G)), []).append((q, u))
def inner(a, b):
    """is there a carriageway the other way on the left of a>b, 3 to 30 m off?"""
    l = math.dist(a, b)
    if l < 1: return False
    u = ((b[0] - a[0]) / l, (b[1] - a[1]) / l); c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for q, v in grid.get((int(c[0] // G) + i, int(c[1] // G) + j), ()):
                d = (q[0] - c[0], q[1] - c[1]); off = -u[1] * d[0] + u[0] * d[1]
                if u[0] * v[0] + u[1] * v[1] < -.8 and 3 < off < 30 and abs(u[0] * d[0] + u[1] * d[1]) < 12: return True
    return False

names, ids, ways = [], {}, []
for x in W:
    run, marks = [], ""
    def close():
        global run, marks
        if len(run) > 1:
            if x["name"] not in names: names.append(x["name"])
            f = []
            for r, lo, la in run: f += [round((la - lat0) * 1e5), round((lo - lon0) * 1e5), ids.setdefault(r, len(ids))]
            ways.append([names.index(x["name"]), x["c"], marks, f])
        run, marks = [], ""
    for a, b in zip(x["pts"], x["pts"][1:]):
        if not shape.covers(shapely.Point((a[1] + b[1]) / 2, (a[2] + b[2]) / 2)): close(); continue
        L, R = x["left"], x["right"]
        if x["one"] and x["c"] <= 1:
            if x["one"] == 1 and inner(m(a), m(b)): L = False
            if x["one"] == -1 and inner(m(b), m(a)): R = False
        if not run: run = [a]
        run.append(b); marks += str((1 if L else 0) + (2 if R else 0))
    close()
json.dump(dict(lat0=lat0, lon0=lon0, names=names, ways=ways), open(f"work/streets-{AREA}.json", "w"), ensure_ascii=False)
print(AREA, len(ways), "ways,", sum(len(x[2]) for x in ways), "segments")

R0 = 6378137.0
def merc(lon, lat): return math.radians(lon) * R0, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R0
x0, y0 = merc(w - .0005, s - .0005); x1, y1 = merc(e + .0005, n + .0005); parts, seen = {}, 0
for k, f in enumerate(sorted(glob.glob("chm/*.tif"))):
    with rasterio.open(f) as r:
        assert r.crs.to_epsg() == 3857, r.crs
        b = r.bounds; a = (max(x0, b.left), max(y0, b.bottom), min(x1, b.right), min(y1, b.top))
        if a[0] >= a[2] or a[1] >= a[3]: continue
        win = from_bounds(*a, r.transform).round_offsets().round_lengths(); z = r.read(1, window=win); t = r.window_transform(win)
        parts[f"m{k}"] = np.packbits(z >= LIMIT); parts[f"i{k}"] = np.array([t.c, t.f, t.a, t.e, *z.shape]); seen += z.size
        print(" ", f, z.shape, "pixel", round(t.a, 2), "canopy", round(float((z >= LIMIT).mean()) * 100, 1), "%")
assert seen, "no canopy height tile covers this council"
np.savez_compressed(f"work/canopy-{AREA}.npz", **parts)
