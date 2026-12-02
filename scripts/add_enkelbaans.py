"""Voegt enkelbaans hectovakken (BAAN 0HRM) toe aan hectovakken.json en houdt alleen
A-wegen en N-wegen die op het A-wegennet aansluiten en minstens MIN_KM lang zijn.
Gebruik: python3 add_enkelbaans.py <open-data-wegonderhoud> <hectovakken.json in> <uit.json>"""
import json, csv, collections, sys, math
import shapely
from shapely.geometry import shape, LineString
from pyproj import Transformer
csv.field_size_limit(10**9)
S, IN, OUT = sys.argv[1:4]
MIN_KM, AANSLUIT_M = 2.0, 1000
toRD = Transformer.from_crs(4326, 28992, always_xy=True)
short = {"Zeer open asfalt beton (ZOAB)": "ZOAB", "Dicht asfaltbeton (DAB)": "DAB", "Cementbeton (CB)": "CB", "Klinkers": "Klinkers"}

base = json.load(open(IN)); F = base["fields"]
hv = [f for f in json.load(open(f"{S}/0_wegennet_en_segmenten/hectovakken_rijkswegen_2026-11.geojson"))["features"] if f["properties"]["BAAN"] == "0HRM"]
print("enkelbaans hectovakken", len(hv))
verh = collections.defaultdict(list)
for r in csv.DictReader(open(f"{S}/2_verhardingstype/weggeg_verhardingen_wegvak_actueel.csv")):
    verh[int(r["wvk_id"])].append((float(r["begafstand"]), float(r["endafstand"]), r["omschr"]))
hist = {}
for r in csv.DictReader(open(f"{S}/1_aanlegjaar_en_deklaaghistorie/deklaaghistorie_per_hectometer_2004-2026.csv")):
    hist[(r["wegnummer"], r["zijde"], round(float(r["hectometer_km"]) * 10))] = r
I3 = f"{S}/3_4_verkeersintensiteit_en_vrachtverkeer"
wd = {r["VBN_ID"]: r for r in csv.DictReader(open(f"{I3}/inweva_werkdag_2025DEC.csv"), delimiter=";")}
w2v = collections.defaultdict(list)
for r in csv.DictReader(open(f"{I3}/inweva_verkeersbanen_2025DEC.csv"), delimiter=";"):
    if r["VBN_ID"] in wd:
        for x in r["NWB_IDS"].split(","):
            if x.strip(): w2v[int(x)].append(r["VBN_ID"])
route = {}
for f in json.load(open(f"{S}/0_wegennet_en_segmenten/nwb_wegvakken_rijkswegen.geojson"))["features"]:
    q = f["properties"]
    if q.get("routeltr") and q.get("routenr"): route[int(q["wvk_id"])] = f'{q["routeltr"]}{int(q["routenr"])}'
sdi = json.load(open(f"{S}/5_onderhoud_gepland_en_afgerond/staat_van_de_infrastructuur_hwn_2026_totaal.geojson"))["features"]
isverh = lambda *v: any(x and "Verharding" in str(x) for x in v)
rel = []
for f in sdi:
    q = f["properties"]
    afg = str(q.get("afgerond_datum"))[:10] if q.get("afgerond_status") == "Afgerond" and isverh(q.get("legenda5a"), q.get("legenda5b")) else None
    plan, uitg = isverh(q.get("legenda2")), isverh(q.get("legenda3a"))
    if afg or plan or uitg: rel.append((shape(f["geometry"]), afg, plan, uitg))
tree = shapely.STRtree([g for g, *_ in rel])

rows = []
for f in hv:
    p = f["properties"]; g = shape(f["geometry"])
    cs = list(g.coords) if g.geom_type == "LineString" else [c for l in g.geoms for c in l.coords]
    w = int(p["WVK_ID"]); weg = p["WEG"][2:]; hm = int(min(p["VAN"], p["TOT"]))
    a, b = p["BEGINAFSTA"], p["EINDAFSTAN"]; mid = (a + min(b, a + 100)) / 2
    t = None
    for (x, y, o) in verh.get(w, []):
        if x <= mid <= y: t = short.get(o, o); break
    if t is None and verh.get(w): t = short.get(verh[w][0][2])
    h = hist.get((weg, "R", hm)) or hist.get((weg, "L", hm))
    if t is None and h and h["deklaag_2026"]: t = h["deklaag_2026"]
    aanleg = bron = None
    if h and h["laatste_wissel_deklaagtype"]: aanleg = int(h["laatste_wissel_deklaagtype"]) - 1; bron = "wissel"
    eerste = int(h["eerste_jaar_in_data"]) if h and h["eerste_jaar_in_data"] else None
    rd = LineString([toRD.transform(x, y) for x, y in cs]); m = rd.interpolate(0.5, normalized=True)
    afg = None; plan = uitg = False
    for j in tree.query(m, predicate="dwithin", distance=25):
        _, af, pl, ui = rel[j]
        if af: afg = max(afg or "", af)
        plan |= pl; uitg |= ui
    if afg and (aanleg is None or int(afg[:4]) > aanleg): aanleg = int(afg[:4]); bron = "sdi"
    vb = [wd[v] for v in w2v.get(w, [])]
    if vb:
        best = max(vb, key=lambda x: int(x["AL_E_WR"] or 0)); I = int(best["AL_E_WR"] or 0); L2 = int(best["L2_E_WR"] or 0); L3 = int(best["L3_E_WR"] or 0)
    else: I = L2 = L3 = None
    c = [round(cs[0][0], 5), round(cs[0][1], 5), round(cs[-1][0], 5), round(cs[-1][1], 5)]
    rows.append([c, weg, "M", hm, t, aanleg, bron, eerste if (eerste and eerste > 2004) else None, I, L2, L3, afg, int(plan), int(uitg), p["DISTRICT"], route.get(w)])

alle = base["rows"] + rows
ri = F.index("route"); wi = F.index("weg")
for r in alle:
    if not r[ri] or r[ri].startswith("E"): r[ri] = "A" + str(int(r[wi]))
# N-wegen: alleen houden als ze lang genoeg zijn en op een A-weg aansluiten
M = 111320; KX = math.cos(math.radians(52.2))
pt = lambda r: ((r[0][0] + r[0][2]) / 2 * KX * M, (r[0][1] + r[0][3]) / 2 * M)
cel = collections.defaultdict(list)
for r in alle:
    if r[ri].startswith("A"): x, y = pt(r); cel[(int(x // AANSLUIT_M), int(y // AANSLUIT_M))].append((x, y))
def bij_a(r):
    x, y = pt(r); gx, gy = int(x // AANSLUIT_M), int(y // AANSLUIT_M)
    return any(math.hypot(x - a, y - b) < AANSLUIT_M for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b in cel[(gx + i, gy + j)])
per = collections.defaultdict(list)
for r in alle:
    if r[ri].startswith("N"): per[r[ri]].append(r)
houd = set()
for n, rs in per.items():
    km = len({(r[3], r[2] if r[2] != "M" else "R") for r in rs} | {(r[3], "L") for r in rs if r[2] == "M"}) / 20
    ok = km >= MIN_KM and any(bij_a(r) for r in rs)
    if ok: houd.add(n)
    print(f"{n:6} {km:6.1f} km {'houden' if ok else 'weg'}")
uit = [r for r in alle if r[ri].startswith("A") or r[ri] in houd]
print("rijen", len(base["rows"]), "+", len(rows), "->", len(uit))
json.dump({"fields": F, "rows": uit}, open(OUT, "w"), separators=(",", ":"))
