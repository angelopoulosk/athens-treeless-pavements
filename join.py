"""Step 4: put the shards together. Usage: python join.py AREA  ->  results/dkAREA/
  all.json           every candidate with the tree share of each photo
  treeless.geojson   the ones that pass: 3 photos or more, over at least 30% of the block, and none with 1% trees, in the format of fitepseto.com
  no-photos.csv      the ones that cannot be judged: fewer than 3 usable photos or all from one spot, and no trees in those"""
import csv, glob, json, math, os, sys
from common import xy, at
AREA = int(sys.argv[1]) if sys.argv[1].isdigit() else sys.argv[1]; OUT = f"results/dk{AREA}" if isinstance(AREA, int) else f"results/{AREA}"; os.makedirs(OUT, exist_ok=True)
rows = [r for f in glob.glob("work/out/*.json") for r in json.load(open(f))]; rows.sort(key=lambda r: (r["k"], r["s"]))
total = len(json.load(open("work/sides.json")))
if len(rows) < total: print(f"WARNING: {total - len(rows)} candidates are missing, a shard failed")
json.dump([{k: r[k] for k in ("k", "s", "street", "m", "near", "dark", "flipped", "trees") if k in r} for r in rows], open(OUT + "/all.json", "w"), ensure_ascii=False)
seen = lambda r: len(r["trees"]) >= 3 and max(t[2] for t in r["trees"]) - min(t[2] for t in r["trees"]) >= .3
ok = [r for r in rows if seen(r) and max(t[0] for t in r["trees"]) < .01]
feat = [dict(type="Feature", properties=dict(k=r["k"], s=r["s"], street=r["street"], m=r["m"], photos=len(r["trees"]), img=r["trees"][0][1], area=AREA),
             geometry=dict(type="LineString", coordinates=[[b, a] for a, b in r["g"]])) for r in ok]
with open(OUT + "/treeless.geojson", "w") as f:
    f.write('{"type":"FeatureCollection","license":"ODbL 1.0 (street lines from OpenStreetMap contributors); photos (c) Mapillary contributors, CC BY-SA 4.0","features":[\n')
    f.write(",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in feat) + "\n]}\n")
none = [r for r in rows if not seen(r) and max([t[0] for t in r["trees"]] + [0]) < .05]
with open(OUT + "/no-photos.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["street", "length_m", "lat", "lng", "heading", "street_view", "block_key", "side"])
    for r in none:
        P = [xy(*p) for p in r["g"]]; m, q = at(P, .5), at(P, .5, 5 if r["s"] == "L" else -5); h = round(math.degrees(math.atan2(q[0] - m[0], q[1] - m[1])) % 360)
        from common import LAT0, LNG0, MX, MY
        la, ln = m[1] / MY + LAT0, m[0] / MX + LNG0
        w.writerow([r["street"], r["m"], f"{la:.6f}", f"{ln:.6f}", h, f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={la:.6f}%2C{ln:.6f}&heading={h}", r["k"], r["s"]])
print(f"{'community ' if isinstance(AREA, int) else ''}{AREA}: {len(rows)} candidates, {len(ok)} pass, {len(none)} without enough photos")
