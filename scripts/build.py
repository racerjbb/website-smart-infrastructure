import json,csv,collections,statistics,sys
import geopandas as gpd, shapely
from shapely.geometry import shape
csv.field_size_limit(10**9)
S=sys.argv[1]; OUT=sys.argv[2]
hv=gpd.read_file(f"{S}/mjpv/x/01-11-2026/hectovakken.shp")
hv=hv[hv.BAAN.str.startswith("1HR")].reset_index(drop=True)
print("hectovakken HR",len(hv))
# --- verharding actueel per wvk_id
verh=collections.defaultdict(list)
for r in csv.DictReader(open(f"{S}/dl/verhardingen_wegvak.csv")):
    verh[int(r["wvk_id"])].append((float(r["begafstand"]),float(r["endafstand"]),r["omschr"]))
short={"Zeer open asfalt beton (ZOAB)":"ZOAB","Dicht asfaltbeton (DAB)":"DAB","Cementbeton (CB)":"CB","Klinkers":"Klinkers"}
# --- history
hist={}
for r in csv.DictReader(open(f"{S}/hist/hist.csv")):
    hist[(r["wegnummer"],r["zijde"],round(float(r["hectometer_km"])*10))]=r
# --- inweva
wd={r["VBN_ID"]:r for r in csv.DictReader(open(f"{S}/inweva/INWEVA_2025/inweva_werkdag_2025DEC.csv"),delimiter=";")}
w2v=collections.defaultdict(list)
for r in csv.DictReader(open(f"{S}/inweva/INWEVA_2025/inweva_verkeersbanen_2025DEC.csv"),delimiter=";"):
    if r["VBN_ID"] not in wd: continue
    for x in r["NWB_IDS"].split(","):
        if x.strip(): w2v[int(x)].append(r["VBN_ID"])
# --- staat vd infra (RD)
sdi=gpd.read_file(f"{S}/sdi/staatvandeinfrastructuurrws_hwn__totaal.geojson")
if sdi.crs is None or sdi.crs.to_epsg()!=28992: sdi=sdi.set_crs(28992,allow_override=True)
def isverh(*vals): return any(v and "Verharding" in str(v) for v in vals)
sdi["afg"]=sdi.apply(lambda r: str(r["afgerond_datum"])[:10] if r["afgerond_status"]=="Afgerond" and isverh(r["legenda5a"],r["legenda5b"]) else None,axis=1)
sdi["plan"]=sdi.apply(lambda r: isverh(r["legenda2"]),axis=1)
sdi["uitg"]=sdi.apply(lambda r: isverh(r["legenda3a"]),axis=1)
sdi["side"]=sdi["sys_code"].fillna("").str[-1]
rel=sdi[(sdi.afg.notna())|sdi.plan|sdi.uitg].reset_index(drop=True)
print("sdi relevant",len(rel), rel.afg.notna().sum(), rel.plan.sum(), rel.uitg.sum())
mids=hv.geometry.interpolate(0.5,normalized=True)
tree=shapely.STRtree(rel.geometry.values)
pairs=tree.query(mids.values,predicate="dwithin",distance=25)
near=collections.defaultdict(list)
for i,j in zip(*pairs): near[i].append(j)
hv4326=hv.to_crs(4326)
route={}
for f in json.load(open(f"{S}/dl/nwb_wegvakken_rijk.geojson"))["features"]:
    q=f["properties"]
    if q.get("routeltr") and q.get("routenr"): route[int(q["wvk_id"])]=f'{q["routeltr"]}{int(q["routenr"])}'

rows=[];stat=collections.Counter()
for i,r in hv.iterrows():
    w=int(r.WVK_ID); weg=r.WEG[2:]; side=r.BAAN[-1]; hm=int(min(r.VAN,r.TOT))
    a,b=r.BEGINAFSTA,r.EINDAFSTAN
    mid=(a+min(b,a+100))/2
    t=None
    for (x,y,o) in verh.get(w,[]):
        if x<=mid<=y: t=short.get(o,o);break
    if t is None and verh.get(w): t=short.get(verh[w][0][2])
    h=hist.get((weg,side,hm))
    if t is None and h and h["deklaag_2026"]: t=h["deklaag_2026"]
    aanleg=None;bron=None
    if h and h["laatste_wissel_deklaagtype"]:
        aanleg=int(h["laatste_wissel_deklaagtype"])-1; bron="wissel"
    eerste=int(h["eerste_jaar_in_data"]) if h else None
    afg=None;plan=False;uitg=False
    for j in near.get(i,[]):
        s=rel.iloc[j]
        if s.side and s.side!=side: continue
        if isinstance(s.afg,str): afg=max(afg or "",s.afg)
        plan|=bool(s.plan); uitg|=bool(s.uitg)
    if afg:
        y=int(afg[:4])
        if aanleg is None or y>aanleg: aanleg=y; bron="sdi"
    vb=[wd[v] for v in w2v.get(w,[])]
    if vb:
        best=max(vb,key=lambda x:int(x["AL_E_WR"] or 0))
        I=int(best["AL_E_WR"] or 0); L2=int(best["L2_E_WR"] or 0); L3=int(best["L3_E_WR"] or 0)
    else: I=L2=L3=None
    g=hv4326.geometry.iloc[i]
    cs=list(g.coords) if g.geom_type=="LineString" else [c for p in g.geoms for c in p.coords]
    c=[round(cs[0][0],5),round(cs[0][1],5),round(cs[-1][0],5),round(cs[-1][1],5)]
    stat["type_"+str(t)]+=1; stat["bron_"+str(bron)]+=1; stat["I" if I else "noI"]+=1; stat["plan"]+=plan; stat["afg"]+=bool(afg)
    rows.append([c,weg,side,hm,t,aanleg,bron,eerste if (eerste and eerste>2004) else None,I,L2,L3,afg,int(plan),int(uitg),r.DISTRICT,route.get(w)])
print(stat)
Is=[x[8] for x in rows if x[8]]; vp=[(x[9]+x[10])/x[8]*100 for x in rows if x[8]]
print("median I",statistics.median(Is),"median vracht%",statistics.median(vp), "p90 I", sorted(Is)[int(.9*len(Is))])
json.dump({"fields":["c","weg","zijde","hm","type","aanlegjaar","bron","eersteRegistratie","intensiteit","middelzwaar","zwaar","afgerondSvdI","gepland2027","uitgesteld","district","route"],"rows":rows},open(OUT,"w"),separators=(",",":"))
