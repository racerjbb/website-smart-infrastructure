"""Bouwt bruggen.json: bruggen en viaducten van Rijkswaterstaat met bouwjaar, type en verkeer.

Gebruik: python3 build_bruggen.py kunstwerken_vlakken.json hectovakken.json staat_van_de_infrastructuur.geojson bruggen.json

Bronnen (Rijkswaterstaat, CC0):
- Kerngis droog, laag kunstwerken_vlakken (WFS geo.rijkswaterstaat.nl/services/ogc/gdr/kerngis_droog/ows),
  soort V (viaduct), BV (vaste brug), BB (beweegbare brug), EC (ecoduct). Veld datumaanleg = bouwjaar.
- hectovakken.json van de Wegdekwijzer: dichtstbijzijnde hectovak geeft weg, hm, district en INWEVA-verkeer.
- Staat van de Infrastructuur 2026: gepland onderhoud / uitgesteld onderhoud aan kunstwerken.
"""
import json, re, sys, math, warnings
warnings.simplefilter("ignore", DeprecationWarning)
from collections import Counter, defaultdict
from shapely.geometry import shape, Point, LineString
from shapely.ops import unary_union, transform
from shapely.strtree import STRtree
from pyproj import Transformer

kw_path, hv_path, svdi_path, out = sys.argv[1:5]
KX = math.cos(math.radians(52.2))
M = 111320

feats = json.load(open(kw_path))["features"]
SOORT = {"V": "Viaduct", "BV": "Vaste brug", "BB": "Beweegbare brug", "EC": "Ecoduct"}
DELEN = re.compile(r"pijler|landhoofd|fundering|poer|schampkant|geluidswering|tunnel|duiker|onderdoorgang|zonnepaneel", re.I)
CODE = re.compile(r"\d{1,2}[A-Z]-\d{2,3}-\d{2}")

groepen = defaultdict(list)
los = []
for f in feats:
    p = f["properties"]
    if p["soort"] not in SOORT or DELEN.search(p["objecttekst"] or ""):
        continue
    g = shape(f["geometry"])
    if g.is_empty:
        continue
    m = CODE.search(p["topcode"] or "")
    if m:
        groepen[m.group(0)].append((p, g))
    else:
        los.append((p, g))

# Delen zonder kunstwerkcode: samenvoegen als ze elkaar (bijna) raken en dezelfde soort hebben
used = [False] * len(los)
for i, (p, g) in enumerate(los):
    if used[i]:
        continue
    used[i] = True
    lijst = [(p, g)]
    buf = g.buffer(0.0002)
    changed = True
    while changed:
        changed = False
        for j in range(len(los)):
            if not used[j] and los[j][0]["soort"] == p["soort"] and buf.intersects(los[j][1]):
                used[j] = True; lijst.append(los[j]); buf = buf.union(los[j][1].buffer(0.0002)); changed = True
    groepen["los-%d" % i].append(lijst[0]) if len(lijst) == 1 else groepen["los-%d" % i].extend(lijst)


def jaar(d):
    if not d:
        return None
    y = int(d[:4])
    return y if 1850 <= y <= 2026 else None


def naam_van(ps):
    for k in ("naam", "alias"):
        c = Counter(p[k] for p in ps if p[k] and not re.match(r"(?i)(nog in te winnen|niet van toepassing|geen informatie|onbekend|-?\d+|brug vast|viaduct)$", p[k].strip()))
        if c:
            return c.most_common(1)[0][0].strip()
    return None


hv = json.load(open(hv_path))
fi = {k: i for i, k in enumerate(hv["fields"])}
segs, rows = [], []
for r in hv["rows"]:
    c = r[fi["c"]]
    segs.append(LineString([(c[0] * KX, c[1]), (c[2] * KX, c[3])]))
    rows.append(r)
tree = STRtree(segs)

# Staat van de Infrastructuur: lijnen bij kunstwerken (viaduct, brug, kunstwerk, KW-nummers)
rd2wgs = Transformer.from_crs(28992, 4326, always_xy=True).transform
KW = re.compile(r"viaduct|brug|kunstwerk|\bKW\b|aquaduct|ecoduct|beweegbare", re.I)
svdi = []
for f in json.load(open(svdi_path))["features"]:
    p = f["properties"]
    teksten = [p.get(k) or "" for k in ("legenda2", "legenda3a", "legenda3b", "legenda4a", "legenda4b", "legenda5a", "legenda5b")]
    hit = [t for t in teksten if KW.search(t) and not re.match(r"(?i)\s*(A\d+\s+)?(verharding|groot onderhoud)", t)]
    if not hit or not f["geometry"]:
        continue
    g = transform(rd2wgs, shape(f["geometry"]))
    g = transform(lambda x, y, z=None: (x * KX, y), g)
    gepland = (p.get("kaart") or "").startswith("Gepland") or (p.get("sub4b_legenda") or "").startswith("Gepland")
    uitgesteld = "Uitgestelde" in (p.get("sub3") or "") or "Uitgestelde" in (p.get("sub4b_legenda") or "")
    inspectie = "inspectie" in ((p.get("sub3") or "") + (p.get("sub4a_legenda") or "")).lower()
    svdi.append((g, hit[0].strip(), gepland, uitgesteld, inspectie))
svtree = STRtree([s[0] for s in svdi])

uit = []
for key, delen in groepen.items():
    ps = [p for p, _ in delen]
    geo = unary_union([g for _, g in delen])
    cen = geo.centroid
    jaren = [jaar(p["datumaanleg"]) for p in ps]
    jaren = [y for y in jaren if y]
    bouwjaar = Counter(jaren).most_common(1)[0][0] if jaren else None
    soort = Counter(p["soort"] for p in ps).most_common(1)[0][0]
    tekst = " ".join((p["objecttekst"] or "") + " " + (p["naam"] or "") + " " + (p["alias"] or "") for p in ps).lower()
    typ = "Beweegbare brug" if soort == "BB" or "beweeg" in tekst else SOORT[soort]
    if "loopbrug" in tekst or "fietsbrug" in tekst or "wandelbrug" in tekst:
        typ = "Fiets- of voetbrug"
    materiaal = "staal" if "staal" in tekst else "beton" if "beton" in tekst else None
    # Dichtstbijzijnde hectovak (binnen 60 m) voor weg, hm en verkeer
    pt = Point(cen.x * KX, cen.y)
    j = tree.nearest(pt)
    d = segs[j].distance(pt) * M
    r = rows[j] if d < 60 else None
    # Staat van de Infrastructuur binnen 80 m
    gepland = uitgesteld = inspectie = False; svnaam = None
    for k in svtree.query(pt.buffer(80 / M)):
        if svdi[k][0].distance(pt) * M < 80:
            svnaam = svnaam or svdi[k][1]
            gepland |= svdi[k][2]; uitgesteld |= svdi[k][3]; inspectie |= svdi[k][4]
    # Omtrek voor de kaart (vereenvoudigd)
    vlak = geo.simplify(0.00002)
    ringen = []
    for poly in getattr(vlak, "geoms", [vlak]):
        if poly.geom_type != "Polygon":
            continue
        ringen.append([[round(x, 6), round(y, 6)] for x, y, *_ in poly.exterior.coords])
    code = None if key.startswith("los-") else key
    uit.append([
        [round(cen.x, 6), round(cen.y, 6)], ringen, code, naam_van(ps), typ, materiaal, bouwjaar,
        (r[fi["route"]] or ("A" + str(int(r[fi["weg"]])))) if r else None,
        r[fi["weg"]] if r else None, r[fi["hm"]] if r else None, r[fi["district"]] if r else None,
        r[fi["intensiteit"]] if r else None, r[fi["middelzwaar"]] if r else None, r[fi["zwaar"]] if r else None,
        int(gepland), int(uitgesteld), int(inspectie), svnaam, round(geo.area * KX * M * M) if geo.area else None,
    ])

velden = ["c", "ringen", "code", "naam", "type", "materiaal", "bouwjaar", "route", "weg", "hm", "district",
          "intensiteit", "middelzwaar", "zwaar", "gepland", "uitgesteld", "inspectie", "svdi", "oppervlak"]
json.dump({"bron": "Rijkswaterstaat Kerngis droog (kunstwerken), CC0", "fields": velden, "rows": uit}, open(out, "w"), separators=(",", ":"), ensure_ascii=False)
print(len(uit), "bruggen;", sum(1 for u in uit if u[6]), "met bouwjaar;", sum(1 for u in uit if u[7]), "aan een rijksweg;",
      sum(u[14] for u in uit), "gepland;", sum(u[15] for u in uit), "uitgesteld;", Counter(u[4] for u in uit))
