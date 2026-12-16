"""Voegt de bruggen en viaducten van de provincies (N-wegen) toe aan bruggen.json.

Gebruik: python3 build_bruggen_provincies.py bgt_overbruggingsdeel_provincies.geojson wegen_extra.json bruggen.json [zuid-holland_kunstwerken_bouwjaar.txt]

Bron: Basisregistratie Grootschalige Topografie (BGT), laag overbruggingsdeel, via PDOK OGC API
(api.pdok.nl/kadaster/bgt/ogc/v1/collections/overbruggingsdeel, bronhouder P0020..P0031 = de twaalf provincies),
alleen actuele objecten (eind_registratie leeg). De BGT heeft geen bouwjaar: deze bruggen zijn grijs (geen informatie).
De dichtstbijzijnde N-weg uit wegen_extra.json (NWB, binnen 40 m) geeft het wegnummer.
Ook de bruggen van Rijkswaterstaat zonder hectovak (N-wegen van het Rijk) krijgen zo een wegnummer.
Zuid-Holland publiceert wel een aanlegjaar (WFS geodata.zuid-holland.nl, verkeer:ABS_W_KUNSTWERKEN, veld Aanlegjaar).
Het optionele vierde bestand bevat die bruggen compact als "lon*1e4,lat*1e4,jaar,type;..." (type V vaste brug,
B beweegbaar, D viaduct, A aquaduct, E ecoduct, L leidingviaduct; zonder RWS en ProRail). Een BGT-brug binnen 40 m
krijgt dat bouwjaar; bruggen uit de lijst zonder BGT-brug worden als punt toegevoegd.
Draai na build_bruggen.py; het script is herhaalbaar (eerdere provinciale rijen worden eerst verwijderd).
"""
import json, math, sys, warnings
warnings.simplefilter("ignore", DeprecationWarning)
from collections import Counter, defaultdict
from shapely.geometry import shape, Point, LineString
from shapely.ops import unary_union
from shapely.strtree import STRtree

bgt_path, ex_path, br_path = sys.argv[1:4]
KX = math.cos(math.radians(52.2)); M = 111320
PROV = {"P0020": "Groningen", "P0021": "Fryslân", "P0022": "Drenthe", "P0023": "Overijssel", "P0024": "Flevoland",
        "P0025": "Gelderland", "P0026": "Utrecht", "P0027": "Noord-Holland", "P0028": "Zuid-Holland", "P0029": "Zeeland",
        "P0030": "Noord-Brabant", "P0031": "Limburg"}
TYPE = {"brug": "Vaste brug", "viaduct": "Viaduct", "fly-over": "Viaduct", "ecoduct": "Ecoduct", "aquaduct": "Aquaduct"}


def sx(g):  # naar ongeveer-metrische coördinaten (lon geschaald)
    from shapely.ops import transform
    return transform(lambda x, y, z=None: (x * KX, y), g)


# N-wegen (en overige wegen) uit wegen_extra.json
ex = json.load(open(ex_path))
segs, segnaam, segbeh = [], [], []
for naam, beh, pts in ex["rows"]:
    for a, b in zip(pts, pts[1:]):
        segs.append(LineString([(a[0] * KX, a[1]), (b[0] * KX, b[1])])); segnaam.append(naam); segbeh.append(beh)
tree = STRtree(segs)


def dichtste_weg(pt, maxm=40):
    """Wegnummer (N…) van de dichtstbijzijnde weg binnen maxm meter, liefst een genummerde weg."""
    kand = [(segs[k].distance(pt) * M, k) for k in tree.query(pt.buffer(maxm / M))]
    kand = sorted((d, k) for d, k in kand if d < maxm)
    for d, k in kand:
        if segnaam[k] and segnaam[k][:1] in "AN" and segnaam[k][1:2].isdigit():
            return segnaam[k], segbeh[k]
    return (segnaam[kand[0][1]], segbeh[kand[0][1]]) if kand else (None, None)


br = json.load(open(br_path))
velden = br["fields"]
if "beheerder" not in velden:
    velden.append("beheerder")
    for r in br["rows"]:
        r.append("Rijkswaterstaat")
fi = {k: i for i, k in enumerate(velden)}
br["rows"] = [r for r in br["rows"] if r[fi["beheerder"]] == "Rijkswaterstaat"]

# RWS-bruggen zonder hectovak: wegnummer van de N-weg
n_rws = 0
for r in br["rows"]:
    if r[fi["route"]] is None:
        naam, _ = dichtste_weg(Point(r[0][0] * KX, r[0][1]))
        if naam and naam[:1] in "AN" and naam[1:2].isdigit():
            r[fi["route"]] = naam; n_rws += 1
rws_geo = [sx(shape({"type": "Polygon", "coordinates": [ring]})) for r in br["rows"] for ring in r[fi["ringen"]][:1] if len(ring) >= 4]
rws_tree = STRtree(rws_geo)

# BGT-delen per provincie; dekken (of ongetypeerde delen) vormen de brug, overige delen geven het type
delen = defaultdict(list)
for f in json.load(open(bgt_path))["features"]:
    p = f["properties"]
    if p["eind_registratie"] is not None or not f["geometry"]:
        continue
    g = shape(f["geometry"])
    if g.is_empty or not g.is_valid:
        g = g.buffer(0)
    delen[p["bronhouder"]].append((p, g))

uit, stats = [], Counter()
for bh, lijst in delen.items():
    dek = [(p, g) for p, g in lijst if p["type_overbruggingsdeel"] in ("dek", None)]
    if not dek:
        continue
    dekgeo = [sx(g) for _, g in dek]
    samen = unary_union([g.buffer(2 / M) for g in dekgeo])
    dektree = STRtree(dekgeo)
    alle = STRtree([sx(g) for _, g in lijst])
    for poly in getattr(samen, "geoms", [samen]):
        geo = unary_union([dekgeo[k] for k in dektree.query(poly) if dekgeo[k].intersects(poly)])
        if geo.area * M * M < 40:   # kleine stukjes (losse dekdelen van een paar m², duikers)
            continue
        cen = poly.centroid
        if any(rws_geo[k].distance(cen) * M < 15 for k in rws_tree.query(cen.buffer(15 / M))):
            stats["dubbel met RWS"] += 1; continue
        naam, beh = dichtste_weg(cen)
        if naam is None:
            stats["niet bij een weg"] += 1; continue
        ps = [lijst[k][0] for k in alle.query(poly) if lijst[k][1].is_valid]
        soorten = Counter(TYPE[p["hoort_bij_typeoverbrugging"]] for p in ps if p["hoort_bij_typeoverbrugging"] in TYPE)
        typ = soorten.most_common(1)[0][0] if soorten else "Brug of viaduct"
        if any(p["overbrugging_is_beweegbaar"] == "true" for p in ps):
            typ = "Beweegbare brug"
        vlak = geo.buffer(0.5 / M).simplify(1 / M)
        ringen = [[[round(x / KX, 6), round(y, 6)] for x, y in q.exterior.coords] for q in getattr(vlak, "geoms", [vlak])
                  if q.geom_type == "Polygon" and not q.is_empty]
        if not ringen:
            continue
        rij = [None] * len(velden)
        rij[fi["c"]] = [round(cen.x / KX, 6), round(cen.y, 6)]
        rij[fi["ringen"]] = ringen
        rij[fi["type"]] = typ
        rij[fi["route"]] = naam if naam[:1] in "AN" and naam[1:2].isdigit() else None
        rij[fi["district"]] = "Provincie " + PROV[bh]
        for k in ("gepland", "uitgesteld", "inspectie"):
            rij[fi[k]] = 0
        rij[fi["oppervlak"]] = round(geo.area * M * M)
        rij[fi["beheerder"]] = "Provincie " + PROV[bh]
        uit.append(rij); stats[PROV[bh]] += 1; stats[typ] += 1

# Zuid-Holland: aanlegjaar uit het eigen kunstwerkenbestand van de provincie
if len(sys.argv) > 4:
    ZT = {"V": "Vaste brug", "B": "Beweegbare brug", "D": "Viaduct", "A": "Aquaduct", "E": "Ecoduct", "L": "Viaduct"}
    zh = [(int(a) / 1e4, int(b) / 1e4, int(c), t) for a, b, c, t in (x.split(",") for x in open(sys.argv[4]).read().strip().split(";"))]
    # punten op dezelfde plek (beweegbare brug + aanbruggen) samenvoegen; de beweegbare brug telt
    plekken = []
    for x, y, j, t in sorted(zh, key=lambda z: z[3] != "B"):
        for q in plekken:
            if math.hypot((q[0] - x) * KX, q[1] - y) * M < 15:
                break
        else:
            plekken.append([x, y, j, t])
    zhrijen = [r for r in uit if r[fi["beheerder"]] == "Provincie Zuid-Holland"]
    geos = [unary_union([sx(shape({"type": "Polygon", "coordinates": [ring]})) for ring in r[fi["ringen"]]]) for r in zhrijen]
    gtree = STRtree(geos)
    gekoppeld = nieuw = 0
    for x, y, j, t in plekken:
        pt = Point(x * KX, y)
        kand = sorted((geos[k].distance(pt) * M, k) for k in gtree.query(pt.buffer(40 / M)))
        kand = [k for d, k in kand if d < 40]
        if kand:
            r = zhrijen[kand[0]]
            if r[fi["bouwjaar"]] is None:
                r[fi["bouwjaar"]] = j; r[fi["type"]] = ZT[t]; gekoppeld += 1
            continue
        if any(rws_geo[k].distance(pt) * M < 20 for k in rws_tree.query(pt.buffer(20 / M))):
            continue   # staat al als brug van Rijkswaterstaat op de kaart
        naam, _ = dichtste_weg(pt, 60)
        rij = [None] * len(velden)
        rij[fi["c"]] = [x, y]; rij[fi["ringen"]] = []; rij[fi["type"]] = ZT[t]; rij[fi["bouwjaar"]] = j
        rij[fi["route"]] = naam if naam and naam[:1] in "AN" and naam[1:2].isdigit() else None
        rij[fi["district"]] = rij[fi["beheerder"]] = "Provincie Zuid-Holland"
        for k in ("gepland", "uitgesteld", "inspectie"):
            rij[fi[k]] = 0
        uit.append(rij); nieuw += 1
    print("Zuid-Holland:", len(plekken), "kunstwerken met aanlegjaar;", gekoppeld, "aan een BGT-brug gekoppeld;", nieuw, "als punt toegevoegd")

br["rows"] += uit
br["bron"] = "Rijkswaterstaat Kerngis droog (kunstwerken), CC0; provincies: BGT overbruggingsdeel (PDOK), CC BY 4.0; aanlegjaar Zuid-Holland: Areaal beheer kunstwerken (provincie Zuid-Holland)"
json.dump(br, open(br_path, "w"), separators=(",", ":"), ensure_ascii=False)
print(len(uit), "provinciale bruggen toegevoegd;", n_rws, "RWS-bruggen kregen een N-wegnummer;", dict(stats))
