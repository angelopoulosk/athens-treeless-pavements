"""Do the fixes help? The 72 council pavements judged by eye (test2.json), every photo read again: as before, turned the right way up, and brightened."""
import json, math, time
import numpy as np, torch
from PIL import Image
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor
from common import xy, at, bearing, nearest
from mly import get, photo
NAME = "nvidia/segformer-b4-finetuned-ade-512-512"
proc = SegformerImageProcessor.from_pretrained(NAME); model = SegformerForSemanticSegmentation.from_pretrained(NAME).eval()
TREE = [int(k) for k, v in model.config.id2label.items() if v.lower().split(",")[0] in ("tree", "palm")]
@torch.no_grad()
def tree_share(im):
    logits = model(**proc(images=im, return_tensors="pt")).logits
    up = torch.nn.functional.interpolate(logits, size=im.size[::-1], mode="bilinear", align_corners=False)
    return round(float(np.isin(up.argmax(1)[0].numpy(), TREE).mean()), 4)
def view(img, rel, pano):
    W, H = img.size
    if pano:
        w = int(W * 150 / 360); x = (int((.5 + rel / 360) % 1 * W) - w // 2) % W; strip = img.crop((0, int(H * .12), W, int(H * .56)))
        both = Image.new("RGB", (W * 2, strip.height)); both.paste(strip, (0, 0)); both.paste(strip, (W, 0)); v = both.crop((x, 0, x + w, strip.height))
    else: v = img.crop(((W // 2, 0, W, int(H * .62)) if rel > 0 else (0, 0, W // 2, int(H * .62))))
    return v.resize((700, int(v.height * 700 / v.width))) if v.width > 700 else v
def down(rot):  # +1: the camera is upright, -1: upside down. rot = OpenSfM's world-to-camera angle-axis vector
    t = np.linalg.norm(rot)
    if t < 1e-9: return 0
    k = np.array(rot) / t; v = np.array([0, 0, -1.0]); return float((v * math.cos(t) + np.cross(k, v) * math.sin(t) + k * k.dot(v) * (1 - math.cos(t)))[1])
def bright(v):  # lift a dark view: gamma so that the median of its lower three quarters reaches 110
    a = np.asarray(v.convert("L")); m = float(np.median(a[a < 235])) if (a < 235).any() else 128
    if m >= 90: return v
    g = math.log(110 / 255) / math.log(max(m, 6) / 255); return v.point([int(255 * (i / 255) ** g) for i in range(256)] * 3)
out = []
for n, r in enumerate(json.load(open("test2.json"))):
    k, s = r["id"].split("#"); P = [xy(*map(float, q.split(","))) for q in k.split("|")]; rows = []
    for old, id, share, when in r["trees"]:
        m = get("/" + id, fields="computed_compass_angle,compass_angle,computed_geometry,geometry,is_pano,computed_rotation,exif_orientation"); im = photo(id)
        if not m or im is None: continue
        g = (m.get("computed_geometry") or m["geometry"])["coordinates"]; p = xy(g[1], g[0]); q = nearest(p, P)[1]
        h = m.get("computed_compass_angle", m.get("compass_angle")); rel = (bearing(p, at(P, min(.8, max(.2, q)), 6 if s == "L" else -6)) - h + 540) % 360 - 180
        d = down(m["computed_rotation"]) if m.get("computed_rotation") else None; im = im.convert("RGB")
        a = view(im, rel, m["is_pano"]); t = im.rotate(180) if d is not None and d < -.3 and not m["is_pano"] else im; b = view(t, rel, m["is_pano"])
        rows.append(dict(id=id, share=share, old=old, now=tree_share(a), up=tree_share(b), light=tree_share(bright(b)), down=None if d is None else round(d, 2), exif=m.get("exif_orientation"), pano=bool(m["is_pano"])))
    out.append(dict(n=n, rows=rows)); print(n + 1, r["find"], [(x["old"], x["now"], x["up"], x["light"], x["down"], x["exif"]) for x in rows], flush=True)
json.dump(out, open("results/test2.json", "w"))
