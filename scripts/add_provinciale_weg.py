"""Voegt een provinciale N-weg als hectovakken toe aan hectovakken.json en haalt hem uit wegen_extra.json.

Gebruik: python3 add_provinciale_weg.py <wegnummer, bv. N501> <hectovakken.json> <wegen_extra.json>
Bron: PDOK Nationaal Wegenbestand (OGC API, collectie wegvakken), CC0. Alleen hoofdrijbanen (bst_code HR).
Elk wegvak wordt in stukken van 100 m geknipt op de hectometrering van het NWB (beginkm/eindkm).
Rijbaan: pos_tv_wol R/L = rechter- of linkerrijbaan, M (of rijrichting B) = enkelbaans, beide richtingen.

Deklaagtype, aanlegjaar en verkeer zijn voor provinciale wegen niet als open data van Rijkswaterstaat
beschikbaar; die velden blijven leeg, zodat de vakken grijs (geen informatie) zijn tot er provinciale data is.
"""
import json, sys, math, urllib.request
from shapely.geometry import shape, LineString
from shapely.ops import substring, linemerge
from pyproj import Transformer

nr, hv_path, ex_path = sys.argv[1:4]
url = ("https://api.pdok.nl/rws/nationaal-wegenbestand-wegen/ogc/v1/collections/wegvakken/items"
       f"?f=json&wegnummer={nr}&limit=1000")
fs = json.load(urllib.request.urlopen(url))["features"]
toRD = Transformer.from_crs(4326, 28992, always_xy=True)
toWGS = Transformer.from_crs(28992, 4326, always_xy=True)

hv = json.load(open(hv_path)); F = hv["fields"]
weg = nr.lstrip("N").zfill(3)
hv["rows"] = [r for r in hv["rows"] if r[F.index("route")] != nr]   # opnieuw draaien mag
nieuw = []
for f in fs:
    p = f["properties"]
    if p["bst_code"] != "HR" or p["beginkm"] is None or p["eindkm"] is None: continue
    g = shape(f["geometry"]); g = linemerge(g) if g.geom_type == "MultiLineString" else g
    if g.geom_type != "LineString": continue
    rd = LineString([toRD.transform(x, y) for x, y in g.coords]); L = rd.length
    b, e = p["beginkm"] * 10, p["eindkm"] * 10   # in hectometers
    if L < 1 or b == e: continue
    zijde = "M" if p["rijrichtng"] == "B" or p["pos_tv_wol"] not in ("R", "L") else p["pos_tv_wol"]
    lo, hi = min(b, e), max(b, e)
    for hm in range(math.floor(lo), math.ceil(hi)):
        a, z = max(lo, hm), min(hi, hm + 1)
        if z - a < 0.05: continue    # stukjes korter dan 5 m overslaan
        # positie langs de geometrie (de digitalisatierichting kan tegen de hectometrering in lopen)
        t = lambda h: (h - b) / (e - b) * L
        s = substring(rd, min(t(a), t(z)), max(t(a), t(z)))
        cs = list(s.coords) if s.geom_type == "LineString" else [s.coords[0], s.coords[0]]
        (x1, y1), (x2, y2) = toWGS.transform(*cs[0][:2]), toWGS.transform(*cs[-1][:2])
        row = {k: None for k in F}
        row.update(c=[round(x1, 5), round(y1, 5), round(x2, 5), round(y2, 5)], weg=weg, zijde=zijde, hm=hm,
                   afgerondSvdI=None, gepland2027=0, uitgesteld=0,
                   district=f'Provincie {p["wegbehnaam"]}', route=nr)
        nieuw.append([row[k] for k in F])
hv["rows"] += nieuw
json.dump(hv, open(hv_path, "w"), separators=(",", ":"), ensure_ascii=False)

ex = json.load(open(ex_path)); n0 = len(ex["rows"])
ex["rows"] = [r for r in ex["rows"] if r[0] != nr]
json.dump(ex, open(ex_path, "w"), separators=(",", ":"), ensure_ascii=False)
print(len(nieuw), "hectovakken toegevoegd voor", nr, "| uit wegen_extra:", n0 - len(ex["rows"]), "lijnen")
