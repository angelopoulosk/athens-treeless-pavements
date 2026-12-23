"""Compares streets.py with what is known for the 7th community: the street file of the site, and the pavements that passed there."""
import json, os, subprocess, sys
def run(**env):
    subprocess.run([sys.executable, "sides.py", "7"], check=True, env={**os.environ, "KEEP_DONE": "1", **env})
    return {(x["k"], x["s"]) for x in json.load(open("work/sides.json"))}
site, osm = run(), run(FROM_OSM="1")
ok = {(f["properties"]["k"], f["properties"]["s"]) for f in json.load(open("results/dk7/treeless.geojson"))["features"]}
print(f"CHECK candidates: {len(site)} from the site's streets and crowns, {len(osm)} from OSM and canopy height, {len(site & osm)} in both")
print(f"CHECK of {len(ok)} pavements that passed, {len(ok & osm)} are still candidates")
