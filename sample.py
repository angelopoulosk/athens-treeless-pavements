"""Photo sheets of pavements where the Meta canopy height map shows nothing (no canopy of 2 m or more), for a check by eye.
Usage: python sample.py AREA HOWMANY. Up to 4 photos per pavement, spread along the block. Panoramas: 150 degrees, the pavement in
the middle. Ordinary cameras: the whole photo, with the half towards the pavement framed. The model's shares go to a separate file."""
import json, os, random, sys, time, numpy as np, torch
from PIL import Image, ImageDraw
from concurrent.futures import ThreadPoolExecutor
src = open("detect.py").read(); b = src.index("NAME = "); c = src.index("rows, t0")
exec(src[:src.index("SHARD, SHARDS")]); exec(src[b:c])
AREA, N = sys.argv[1], int(sys.argv[2]); OUT = f"results/sample-{AREA}"; os.makedirs(OUT, exist_ok=True)
C2, C3 = (json.load(open(f"work/cover{m}-{AREA}.json")) for m in (2, 3))
S = json.load(open("work/sides.json")); G, grid = 30, {}
for i in json.load(open("work/images.json")):
    p = xy(i[1], i[2]); grid.setdefault((int(p[0] // G), int(p[1] // G)), []).append((i, p))
def pick(s):
    P = [xy(*p) for p in s["g"]]; near, seen = [], set()
    for x, y in [at(P, q / 20) for q in range(21)]:
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for i, p in grid.get((int(x // G) + a, int(y // G) + b), ()):
                    if i[0] in seen: continue
                    seen.add(i[0]); d, share = nearest(p, P)
                    if d > 12: continue
                    rel = (bearing(p, at(P, min(.8, max(.2, share)), 6 if s["s"] == "L" else -6)) - i[4] + 540) % 360 - 180
                    if not i[5] and not 15 <= abs(rel) <= 110: continue
                    near.append((share, i, rel))
    out = []
    for want in (.5, .2, .8, .35):
        left = [z for z in near if z[1][0] not in {o[1][0] for o in out}]
        if left: out.append(min(left, key=lambda z: abs(z[0] - want) + (0 if z[1][5] else .25) + (0 if summer(z[1][3]) else .15)))
    return out
key = lambda s: s["k"] + "#" + s["s"]
zero = [s for s in S if C2.get(key(s)) and C2[key(s)][0] == 0 and s["m"] >= 30]; have = [s for s in zero if len(pick(s)) >= 2]
print(AREA, "pavements", len(C2), "candidates", len(S), "| no canopy at 2 m:", len(zero), "| with 2 photos or more:", len(have))
random.seed(11); T = random.sample(have, min(N, len(have))); info = []
for q in range(0, len(T), 6):
    sheet = Image.new("RGB", (4 * 500, 6 * 330), "white"); d = ImageDraw.Draw(sheet)
    for r, s in enumerate(T[q:q + 6]):
        n = q + r; ph = pick(s); sh = []
        with ThreadPoolExecutor(4) as ex: ims = list(ex.map(lambda z: photo(z[1][0]), ph))
        d.text((4, r * 330 + 2), f"#{n}  {s['street']}  {s['m']} m", fill="black")
        for k, ((share, i, rel), im) in enumerate(zip(ph, ims)):
            if im is None: continue
            sh.append(round(tree_share(view(im, rel, i[5])), 3)); W, H = im.size
            if i[5]:
                w = int(W * 150 / 360); x = (int((.5 + rel / 360) % 1 * W) - w // 2) % W; st = im.crop((0, int(H * .2), W, int(H * .72)))
                both = Image.new("RGB", (W * 2, st.height)); both.paste(st, (0, 0)); both.paste(st, (W, 0)); v = both.crop((x, 0, x + w, st.height)); v.thumbnail((494, 296))
            else:
                v = im.copy(); v.thumbnail((494, 296)); e = ImageDraw.Draw(v); a = v.width // 2; e.rectangle((a, 1, v.width - 2, v.height - 2) if rel > 0 else (1, 1, a, v.height - 2), outline="red", width=3)
            sheet.paste(v, (k * 500, r * 330 + 30)); d.text((k * 500 + 4, r * 330 + 16), f"{time.strftime('%Y-%m', time.gmtime(i[3] / 1000))} at {share:.0%} {'pano' if i[5] else 'cam'}", fill="black")
        P = s["g"]; info.append(dict(n=n, key=key(s), street=s["street"], m=s["m"], mid=P[len(P) // 2], shares=sh, imgs=[z[1][0] for z in ph], meta3=C3[key(s)][0]))
    sheet.save(f"{OUT}/sheet-{q // 6:02d}.jpg", quality=80)
json.dump(info, open(f"{OUT}/model.json", "w"), ensure_ascii=False)
json.dump({key(s): [C2[key(s)][0], C3[key(s)][0]] for s in S}, open(f"{OUT}/cover.json", "w"))
