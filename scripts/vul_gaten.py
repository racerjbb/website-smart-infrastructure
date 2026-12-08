"""Dicht gaten in genummerde N-wegen in wegen_extra.json.

Waar een N-weg door een dorp of stad loopt, beheert vaak de gemeente hem en staat er in het NWB geen wegnummer bij.
Voor elk paar losse uiteinden van dezelfde N-weg (binnen 3 km van elkaar) worden de NWB-wegvakken in dat gebied
opgehaald (PDOK OGC API, bbox) en wordt de kortste verbinding over die wegvakken toegevoegd.

Gebruik: python3 vul_gaten.py wegen_extra.json wegen_extra.json
"""
import json, sys, math, heapq, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

src, out = sys.argv[1], sys.argv[2]
KX = math.cos(math.radians(52.2)); M = 111320
d = json.load(open(src)); rows = d["rows"]
dist = lambda a, b: math.hypot((a[0] - b[0]) * KX, a[1] - b[1]) * M

ends = []
for k, (n, b, p) in enumerate(rows):
    if n.startswith("N"):
        ends += [(p[0], n), (p[-1], n)]
grid = defaultdict(list)
cel = lambda pt, s: (int(pt[0] * KX * M // s), int(pt[1] * M // s))
for i, (pt, n) in enumerate(ends): grid[cel(pt, 50)].append(i)
def heeft_buur(i):
    pt = ends[i][0]; gx, gy = cel(pt, 50)
    return any(j != i and dist(ends[j][0], pt) < 20 for a in (-1, 0, 1) for c in (-1, 0, 1) for j in grid[(gx + a, gy + c)])
los = [i for i in range(len(ends)) if not heeft_buur(i)]
per = defaultdict(list)
for i in los: per[ends[i][1]].append(i)
paren = []
for n, idx in per.items():
    gebruikt = set()
    kand = sorted((dist(ends[a][0], ends[b][0]), a, b) for x, a in enumerate(idx) for b in idx[x + 1:])
    for dd, a, b in kand:
        if dd > 3000 or a in gebruikt or b in gebruikt: continue
        gebruikt |= {a, b}; paren.append((n, ends[a][0], ends[b][0], dd))
print(len(los), "losse uiteinden,", len(paren), "paren", file=sys.stderr)

def haal(par):
    n, a, b, dd = par
    pad = 0.004
    bbox = f"{min(a[0], b[0]) - pad},{min(a[1], b[1]) - pad * 0.6},{max(a[0], b[0]) + pad},{max(a[1], b[1]) + pad * 0.6}"
    url = f"https://api.pdok.nl/rws/nationaal-wegenbestand-wegen/ogc/v1/collections/wegvakken/items?f=json&limit=1000&bbox={bbox}"
    lijnen = []
    try:
        while url:
            j = json.load(urllib.request.urlopen(url, timeout=120))
            for f in j["features"]:
                p = f["properties"]
                if p["bst_code"] in ("FP", "BUS", "PKB", "PKP", "PP", "PC", "VP", "TN", "OVB", "CADO", "RP"): continue
                g = f["geometry"]; cs = g["coordinates"] if g["type"] == "LineString" else [c for l in g["coordinates"] for c in l]
                lijnen.append(cs)
            url = next((l["href"] for l in j["links"] if l["rel"] == "next"), None)
    except Exception as e:
        print("fout", e, file=sys.stderr); return None
    # graaf over de wegvakken; knopen op 1 m afgerond
    key = lambda c: (round(c[0] * KX * M), round(c[1] * M))
    adj = defaultdict(list)
    for cs in lijnen:
        L = sum(dist(cs[i - 1], cs[i]) for i in range(1, len(cs)))
        u, v = key(cs[0]), key(cs[-1])
        adj[u].append((v, L, cs)); adj[v].append((u, L, cs[::-1]))
    def dichtste(pt):
        k0 = key(pt); best = min(adj, key=lambda k: (k[0] - k0[0]) ** 2 + (k[1] - k0[1]) ** 2, default=None)
        return best if best and math.hypot(best[0] - k0[0], best[1] - k0[1]) < 40 else None
    s, t = dichtste(a), dichtste(b)
    if not s or not t: return None
    D = {s: 0}; prev = {}; h = [(0, s)]
    while h:
        du, u = heapq.heappop(h)
        if u == t: break
        if du > D.get(u, 1e18) or du > dd * 3 + 500: continue
        for v, L, cs in adj[u]:
            if du + L < D.get(v, 1e18): D[v] = du + L; prev[v] = (u, cs); heapq.heappush(h, (du + L, v))
    if t not in prev: return None
    pts = []; u = t
    while u != s:
        pu, cs = prev[u]; pts = [list(c) for c in cs] + pts[1:]; u = pu
    from shapely.geometry import LineString
    l = LineString([(c[0], c[1]) for c in pts]).simplify(0.00004)
    return [n, "gemeente of andere beheerder", [[round(x, 5), round(y, 5)] for x, y, *_ in l.coords]]

with ThreadPoolExecutor(12) as ex:
    extra = [r for r in ex.map(haal, paren) if r]
rows += extra
json.dump(d, open(out, "w"), separators=(",", ":"), ensure_ascii=False)
print(len(extra), "gaten gedicht,", round(sum(sum(dist(r[2][i - 1], r[2][i]) for i in range(1, len(r[2]))) for r in extra) / 1000), "km toegevoegd")
