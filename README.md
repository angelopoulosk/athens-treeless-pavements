# Athens: pavements without trees

Finds pavements in the Municipality of Athens that probably have no street trees, using open data. The finds are shown as unconfirmed on [fitepseto.com](https://fitepseto.com) (Χάρτες Pro, «Εντοπισμός με AI»), where people check them on foot or from photos.

**These are guesses, not facts.** In a test on pavements already checked by hand, 51 of the 56 that passed this kind of check (91%) had no trees. The typical mistakes are bare trees in winter, trees hidden between two photos, and trees planted after the photo was taken.

## How it works

For the councils around Athens, `streets.py` first builds the street network from OpenStreetMap, and the 1 m canopy height map stands in for the crowns, which exist only for the Municipality of Athens. A council's pavement is left out when more than 30% of it is under canopy of 3 m or higher.

1. `sides.py`: splits the streets into pavements, corner to corner, and keeps those where satellite tree crowns cover at most 10%.
2. `images.py`: finds the Mapillary photos near them.
3. `detect.py`: looks at up to 6 photos per pavement with SegFormer-B4 (ADE20K), which tells trees from other plants.
4. `join.py`: keeps the pavements with at least 3 photos and no photo with 1% trees or more.

Results go to `results/dkN/`, one folder per municipal community (1 to 7), and `results/<council>/` for the councils of `data/councils.json`.

## Run it

Add a [Mapillary access token](https://www.mapillary.com/dashboard/developers) as the repository secret `MAPILLARY_TOKEN`. Then write community numbers in `run.txt`, such as `2 3 4`, or council ids, and push, or start «detect» from the Actions tab. They run one after the other.

## Licences

The code is MIT. The data is not:

- `data/streets-*.json`, `data/areas.json` and the street lines in `results/`: © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).
- `data/crowns.csv.gz`: centre and radius of each crown in [Urban ReLeaf, Individual Tree Crown Maps, Athens](https://doi.org/10.5281/zenodo.25041885), CC BY 4.0.
- `data/councils.json`: council boundaries, © OpenStreetMap contributors, ODbL.
- Canopy height: [Meta and World Resources Institute](https://registry.opendata.aws/dataforgood-fb-forests/), CC BY 4.0. Read during a run, not stored here.
- Photos: © Mapillary contributors, CC BY-SA 4.0. No photos are stored here, only their ids.
