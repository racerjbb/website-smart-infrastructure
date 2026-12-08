"""Bouwt water.json (meren, plassen, rivieren en kanalen) uit TOP250NL (Kadaster/PDOK, CC BY 4.0).

Gebruik: python3 build_water.py top250nl_Compleet.gpkg water.json
Bron: https://service.pdok.nl/kadaster/brt-topnl/atom/downloads/top250nl_Compleet.gpkg
"""
import json, sqlite3, struct, sys
from shapely import wkb
from shapely.ops import transform
from pyproj import Transformer

src, out = sys.argv[1], sys.argv[2]
rd2wgs = Transformer.from_crs(28992, 4326, always_xy=True).transform


def geom(blob):
    flags = blob[3]
    env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
    return wkb.loads(bytes(blob[8 + env:]))


def rnd(coords, d=4):
    pts, last = [], None
    for x, y in coords:
        p = (round(x, d), round(y, d))
        if p != last:
            pts.append(list(p)); last = p
    return pts


c = sqlite3.connect(src)
vlakken = []
for blob, typ, breedte in c.execute("select geom, type_water, breedteklasse from top250nl_waterdeel_vlak"):
    if typ not in ("meer, plas", "waterloop"):
        continue
    g = geom(blob).simplify(15)
    if g.is_empty or g.area < 40000:  # kleiner dan 4 ha weglaten
        continue
    g = transform(rd2wgs, g)
    for p in getattr(g, "geoms", [g]):
        ringen = [rnd(p.exterior.coords)] + [rnd(r.coords) for r in p.interiors if len(r.coords) > 3]
        if len(ringen[0]) >= 4:
            vlakken.append(ringen)

lijnen = []
KLASSE = {"50 - 125 meter": 2, "12 - 50 meter": 1}
for blob, breedte in c.execute("select geom, breedteklasse from top250nl_waterdeel_lijn"):
    k = KLASSE.get(breedte)
    if not k:
        continue
    g = transform(rd2wgs, geom(blob).simplify(10))
    for l in getattr(g, "geoms", [g]):
        pts = rnd(l.coords)
        if len(pts) >= 2:
            lijnen.append([k, pts])

json.dump({"bron": "TOP250NL, Kadaster (CC BY 4.0)", "vlakken": vlakken, "lijnen": lijnen}, open(out, "w"), separators=(",", ":"))
print(len(vlakken), "vlakken,", len(lijnen), "lijnen")
