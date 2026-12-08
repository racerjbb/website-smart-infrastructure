"""Bouwt wegen_extra.json: rijks- en provinciale wegen uit het NWB die niet in hectovakken.json zitten.
Deze wegen worden grijs getekend: er is (nog) geen open informatie over deklaag, leeftijd en verkeer.

Gebruik: python3 build_wegen_extra.py nwb_R.json nwb_P.json hectovakken.json wegen_extra.json
Bron: PDOK Nationaal Wegenbestand (OGC API, collectie wegvakken, filter wegbehsrt=R en P), CC0.
"""
import json, sys, math, warnings
from collections import defaultdict, Counter
from shapely.geometry import shape, LineString, MultiLineString
from shapely.ops import linemerge
from shapely.strtree import STRtree
warnings.simplefilter("ignore")

r_path, p_path, hv_path, out = sys.argv[1:5]
KX = math.cos(math.radians(52.2)); M = 111320
hv = json.load(open(hv_path)); ci = hv["fields"].index("c")
segs = [LineString([(r[ci][0] * KX, r[ci][1]), (r[ci][2] * KX, r[ci][3])]) for r in hv["rows"]]
tree = STRtree(segs)

groepen = defaultdict(list); n_in = n_uit = 0
for path in (r_path, p_path):
    for f in json.load(open(path))["features"]:
        p = f["properties"]
        if p["bst_code"] not in ("HR", "RB", "NRB", "PAR", "TRB", "DST", "", None):  # geen fietspaden, op-/afritten, parkeer- en busbanen
            continue
        g = shape(f["geometry"])
        if g.is_empty: continue
        lines = list(getattr(g, "geoms", [g]))
        # al gedekt door een hectovak? (midden binnen 30 m)
        mid = g.interpolate(0.5, normalized=True)
        from shapely.geometry import Point
        pt = Point(mid.x * KX, mid.y)
        j = tree.nearest(pt)
        if segs[j].distance(pt) * M < 30:
            n_in += 1; continue
        n_uit += 1
        naam = p["wegnummer"] or p["stt_naam"] or ""
        beh = p["wegbehnaam"] or ""
        groepen[(naam, beh)].extend(lines)

uit = []
for (naam, beh), lines in groepen.items():
    merged = linemerge(MultiLineString(lines))
    for l in getattr(merged, "geoms", [merged]):
        l = l.simplify(0.00004)
        pts = []
        for x, y, *_ in l.coords:
            q = [round(x, 5), round(y, 5)]
            if not pts or pts[-1] != q: pts.append(q)
        if len(pts) >= 2: uit.append([naam, beh, pts])
json.dump({"bron": "PDOK Nationaal Wegenbestand (wegbeheerder Rijk en provincies), CC0", "fields": ["naam", "beheerder", "punten"], "rows": uit},
          open(out, "w"), separators=(",", ":"), ensure_ascii=False)
km = sum(sum(math.hypot((b[0]-a[0])*KX, b[1]-a[1]) for a, b in zip(r[2], r[2][1:])) for r in uit) * M / 1000
print(n_in, "al in hectovakken;", n_uit, "extra wegvakken;", len(uit), "lijnen;", round(km), "km")
