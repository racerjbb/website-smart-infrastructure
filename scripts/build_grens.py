"""Bouwt grens.json: de landsgrens van Nederland inclusief binnenwater en kustwater (BRK-landgebied),
waarop de luchtfoto in de satellietweergave wordt afgeknipt.

Gebruik: python3 build_grens.py grens.json
Bron: PDOK Bestuurlijke gebieden, collectie landgebied (Kadaster, CC BY 4.0).
"""
import json, sys, urllib.request
from shapely.geometry import shape
url = "https://api.pdok.nl/kadaster/bestuurlijkegebieden/ogc/v1/collections/landgebied/items?f=json&limit=10"
g = shape(json.load(urllib.request.urlopen(url))["features"][0]["geometry"]).simplify(0.0001)
polys = []
for p in getattr(g, "geoms", [g]):
    rings = [p.exterior] + [r for r in p.interiors if len(r.coords) > 4]
    polys.append([[[round(x, 5), round(y, 5)] for x, y, *_ in r.coords] for r in rings])
json.dump({"bron": "PDOK Bestuurlijke gebieden, landgebied (Kadaster, CC BY 4.0)", "polygonen": polys}, open(sys.argv[1], "w"), separators=(",", ":"))
