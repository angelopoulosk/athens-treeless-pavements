"""Step 1: the candidate pavements of one community.
A pavement is one side of a block, corner to corner, with the same key and side as on fitepseto.com. It is a candidate when
tree crowns seen from the satellite cover at most 10% of it, nobody has reported a tree pit or stump on it, it is at least
20 m long, and nobody has answered it on the site yet. For a council outside Athens the canopy height map (3 m or more) takes the place of the crowns, which exist only for Athens.
Usage: python sides.py AREA  ->  work/sides.json"""
import csv, gzip, json, math, os, re, sys, urllib.request
from common import xy, length, LAT0, LNG0, MX, MY
os.makedirs("work", exist_ok=True)
AREA = sys.argv[1]; FAR = not AREA.isdigit() or bool(os.environ.get("FROM_OSM"))  # built by streets.py
d = json.load(open(f"{'work' if FAR else 'data'}/streets-{AREA}.json"))
OFFSET = [9, 7, 5, 4]  # metres from the middle of the street to the pavement, per street class

# ---------- the street network, walked as the site walks it ----------
pos, adj, ends, ways, seg = {}, {}, {}, [], {}
for name, cls, marks, f in d["ways"]:
    ids = [f[i + 2] for i in range(0, len(f), 3)]
    for i in range(0, len(f), 3): pos.setdefault(f[i + 2], (round(d["lat0"] + f[i] * 1e-5, 5), round(d["lon0"] + f[i + 1] * 1e-5, 5)))
    for i, (a, b) in enumerate(zip(ids, ids[1:])):
        adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
        m = int(marks[i]) if i < len(marks) else 0
        seg[a, b] = (bool(m & 1), bool(m & 2)); seg[b, a] = (bool(m & 2), bool(m & 1))  # has a pavement on the left, on the right
    for e in (0, len(ids) - 1): ends.setdefault(ids[e], []).append((len(ways), e))
    ways.append((d["names"][name] or "", cls, ids))
def walk(w, i, step):
    out = []
    for _ in range(600):
        n = ways[w][2][i]; out.append(n)
        if len(adj[n]) != 2: break
        if 0 <= i + step < len(ways[w][2]): i += step; continue
        nxt = next(((w2, e) for w2, e in ends.get(n, []) if w2 != w), None)
        if not nxt: break
        w, e = nxt; step = 1 if e == 0 else -1; i = e + step
        if not 0 <= i < len(ways[w][2]): break
    return out
blocks = {}
for w, (name, cls, ids) in enumerate(ways):
    for i in range(len(ids) - 1):
        P = walk(w, i, -1)[::-1] + walk(w, i + 1, 1)
        A, B = (",".join(repr(v) for v in pos[n]) for n in (P[0], P[-1]))
        if A > B: P = P[::-1]; A, B = B, A
        blocks.setdefault(f"{A}|{B}", (P, name, cls))

# ---------- public data of the site: reports, confirmed and answered pavements ----------
def site():
    if os.environ.get("SITE_DATA"): return json.load(open(os.environ["SITE_DATA"]))  # a saved copy, for offline tests
    js = urllib.request.urlopen(urllib.request.Request("https://fitepseto.com/app.js", headers={"User-Agent": "athens-treeless-pavements"}), timeout=60).read().decode()
    url, key = (re.search(k + r':\s*"([^"]+)"', js).group(1) for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY"))  # the public, read-only settings
    def call(path, body=None):
        r = urllib.request.Request(url + "/rest/v1/" + path, data=body, headers={"apikey": key, "Authorization": "Bearer " + key, "Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(r, timeout=60))
    reports, n = [], 0
    while True:
        page = call(f"reports_public?select=lat,lng&order=id&offset={n}&limit=1000"); reports += page; n += 1000
        if len(page) < 1000: break
    done = call("rpc/no_trees_list", b"{}") + call("rpc/no_tree_ai_hidden", b"{}")
    return {"reports": reports, "done": [[x["k"], x["s"]] for x in done]}
S = site()
done = set() if os.environ.get("KEEP_DONE") else {tuple(x) for x in S["done"]}

G = 20
def grid(points):
    g = {}
    for p in points: g.setdefault((int(p[0] // G), int(p[1] // G)), []).append(p)
    return g
def around(g, x, y):
    for i in (-1, 0, 1):
        for j in (-1, 0, 1): yield from g.get((int(x // G) + i, int(y // G) + j), ())
crowns = grid([(*xy(float(r["lat"]), float(r["lng"])), float(r["r_m"])) for r in csv.DictReader(gzip.open("data/crowns.csv.gz", "rt"))])
if FAR or os.environ.get("META"):
    import numpy as np
    z = np.load(f"work/canopy-{AREA}.npz"); TILES = []
    for k in z.files:
        if k[0] == "m": c, f, a, e, h, w = z["i" + k[1:]]; h, w = int(h), int(w); TILES.append((c, f, a, e, h, w, np.unpackbits(z[k])[:h * w].reshape(h, w)))
    def covered(x, y):
        la, ln = y / MY + LAT0, x / MX + LNG0; mx = math.radians(ln) * 6378137; my = math.log(math.tan(math.pi / 4 + math.radians(la) / 2)) * 6378137
        for c, f, a, e, h, w, g in TILES:
            i, j = int((my - f) // e), int((mx - c) // a)
            if 0 <= i < h and 0 <= j < w: return bool(g[i, j])
        return False
else:
    def covered(x, y): return any(math.hypot(x - c[0], y - c[1]) < c[2] + .5 for c in around(crowns, x, y))
reports = grid([(*xy(r["lat"], r["lng"]), 0) for r in S["reports"] if r.get("lat") is not None])
def look(P, sgn, near, far):
    """share of 2 m steps with a crown over the pavement, and whether a report lies on it"""
    hit = n = 0; rep = False
    for a, b in zip(P, P[1:]):
        l = math.dist(a, b)
        if l < .01: continue
        ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; t = 1.0
        while t < l:
            cx, cy = a[0] + ux * t, a[1] + uy * t; n += 1; over = False
            for o in (near, (near + far) / 2, far):
                x, y = cx - uy * o * sgn, cy + ux * o * sgn
                over = over or covered(x, y)
            hit += over
            rep = rep or any(math.hypot(c[0] - cx, c[1] - cy) < far + 4 and (-uy * (c[0] - cx) + ux * (c[1] - cy)) * sgn > 0 for c in around(reports, cx, cy))
            t += 2
    return (hit / n if n else 1), rep

# Crowns: 10%. The canopy height map also shows garden trees over the fence: at 10% it left out 69 of 202 pavements that walkers
# found treeless, at 30% it loses few, and the photos decide (branch meta-test, 23 Dec 2026).
COVER = {}
LIMIT = .30 if FAR else .10
out, count = [], dict(sides=0, crowns=0, reports=0, answered=0)
for key, (ids, name, cls) in blocks.items():
    g = [pos[n] for n in ids]; P = [xy(*p) for p in g]; L = length(P)
    if L < 20: continue
    for k, side in enumerate("LR"):
        if not any(seg[a, b][k] for a, b in zip(ids, ids[1:])): continue
        count["sides"] += 1; o = OFFSET[cls]
        cover, rep = look(P, 1 if side == "L" else -1, max(2, o - 2), o + 3)
        COVER[f"{key}#{side}"] = [round(cover, 3), name, round(L)]
        if cover > LIMIT: count["crowns"] += 1; continue
        if rep: count["reports"] += 1; continue
        if (key, side) in done: count["answered"] += 1; continue
        out.append(dict(k=key, s=side, street=name, m=round(L), g=g))
out.sort(key=lambda x: (x["k"], x["s"]))
json.dump(out, open("work/sides.json", "w"), ensure_ascii=False)
print(f"{'community ' if AREA.isdigit() else ''}{AREA}: {count['sides']} pavements of 20 m or more; left out: {count['crowns']} with crowns, {count['reports']} with reports, "
      f"{count['answered']} answered; {len(out)} candidates, {sum(x['m'] for x in out) / 1000:.1f} km")

if os.environ.get("COVER_OUT"): json.dump(COVER, open(os.environ["COVER_OUT"], "w"), ensure_ascii=False)
