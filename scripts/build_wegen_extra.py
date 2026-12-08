"""Bouwt wegen_extra.json: rijks- en provinciale wegen uit het NWB die niet in hectovakken.json zitten.
Deze wegen worden grijs getekend: er is (nog) geen open informatie over deklaag, leeftijd en verkeer.

Gebruik: python3 build_wegen_extra.py nwb_R.json nwb_P.json nwb_N_gemeente_waterschap.json hectovakken.json wegen_extra.json
Bron: PDOK Nationaal Wegenbestand (OGC API, collectie wegvakken), CC0:
- filter wegbehsrt=R en wegbehsrt=P (rijks- en provinciale wegen)
- filter wegnummer=N1..N999, alleen beheerder gemeente/waterschap: de stukken van N-wegen door dorpen en steden,
  zodat de N-wegen niet onderbroken worden waar de beheerder wisselt.
"""
import json, sys, math, warnings
from collections import defaultdict, Counter
from shapely.geometry import shape, LineString, MultiLineString
from shapely.ops import linemerge
from shapely.strtree import STRtree
warnings.simplefilter("ignore")

r_path, p_path, gw_path, hv_path, out = sys.argv[1:6]
KX = math.cos(math.radians(52.2)); M = 111320
hv = json.load(open(hv_path)); ci = hv["fields"].index("c")
fw, fr = hv["fields"].index("weg"), hv["fields"].index("route")
a_wegen = {int(r[fw]) for r in hv["rows"] if (r[fr] or "A").startswith(("A", "E"))}
HOOFD = ("HR", "RB", "NRB", "PAR", "TRB", "DST", "", None)
KRUIS = ("VBW", "VBR", "VBD", "VBS", "VBK", "VBI", "GRB")   # verbindings- en kruispuntvakken: alleen bij genummerde wegen
segs = [LineString([(r[ci][0] * KX, r[ci][1]), (r[ci][2] * KX, r[ci][3])]) for r in hv["rows"]]
tree = STRtree(segs)

groepen = defaultdict(list); n_in = n_uit = 0
from shapely.geometry import Point
def dichtbij(x, y, m):
    pt = Point(x * KX, y); j = tree.nearest(pt)
    return segs[j].distance(pt) * M < m

for path in (r_path, p_path, gw_path):
    for f in json.load(open(path))["features"]:
        p = f["properties"]
        nr = p["wegnummer"] or ""
        if nr.isdigit():   # rijkswegen staan in het NWB als "057": A of N bepalen
            nr = ("A" if int(nr) in a_wegen else "N") + str(int(nr))
        p["wegnummer"] = nr
        # geen fietspaden, op-/afritten, parkeer- en busbanen
        if p["bst_code"] not in HOOFD and not (nr and p["bst_code"] in KRUIS):
            continue
        g = shape(f["geometry"])
        if g.is_empty: continue
        lines = list(getattr(g, "geoms", [g]))
        # al gedekt door een hectovak? Alleen als begin, midden en eind alle drie op een hectovak liggen (binnen 15 m)
        mid = g.interpolate(0.5, normalized=True)
        c0, c1 = lines[0].coords[0], lines[-1].coords[-1]
        if dichtbij(mid.x, mid.y, 15) and dichtbij(c0[0], c0[1], 15) and dichtbij(c1[0], c1[1], 15):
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
