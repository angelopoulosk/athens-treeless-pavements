"""Mapillary Graph API. The token comes from the MAPILLARY_TOKEN secret and is never printed or written."""
import io, json, os, sys, time, urllib.parse, urllib.request
TOKEN = os.environ.get("MAPILLARY_TOKEN", "")
def get(path, **q):
    url = "https://graph.mapillary.com" + path + "?" + urllib.parse.urlencode({**q, "access_token": TOKEN})
    for n in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r: return json.load(r)
        except Exception as e:  # never print the URL: it holds the token
            print("  retry", n + 1, path, str(e).replace(TOKEN or "\0", "***")[:100], file=sys.stderr); time.sleep(2 + 3 * n)
    return None
def photo(image_id):
    from PIL import Image
    url = (get("/" + image_id, fields="thumb_2048_url") or {}).get("thumb_2048_url")
    for n in range(3 if url else 0):
        try:
            with urllib.request.urlopen(url, timeout=60) as r: return Image.open(io.BytesIO(r.read())).convert("RGB")
        except Exception as e: print("  photo retry", n + 1, type(e).__name__, file=sys.stderr); time.sleep(2)
    return None
