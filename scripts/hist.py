import shapefile,csv,sys,math,collections
D=sys.argv[1]; out=sys.argv[2]
years=list(range(2004,2027))
grid={}  # (weg,side,hm) -> {year:(type,klk)}
for y in years:
    r=shapefile.Reader(f"{D}/k{y}/verhardingen")
    for rec in r.iterRecords():
        rd=rec.as_dict(); t,b,e,w,s,k=rd["OMSCHR"],rd["BEGINKM"],rd["EINDKM"],rd["WEGNUMMER"],rd["IZI_SIDE"],rd["FK_VELD4"]
        lo,hi=sorted((b,e))
        for hm in range(math.floor(lo*10+0.5), math.floor(hi*10+0.5)):
            mid=(hm+0.5)/10
            if lo<=mid<=hi:
                grid.setdefault((w,s,hm),{})[y]=(t,k)
short={"Zeer open asfalt beton (ZOAB)":"ZOAB","Dicht asfaltbeton (DAB)":"DAB","Cementbeton (CB)":"CB"}
with open(out,"w",newline="") as f:
    wr=csv.writer(f)
    wr.writerow(["wegnummer","zijde","hectometer_km","deklaag_2026","eerste_jaar_in_data","laatste_wissel_deklaagtype","aantal_deklaagwissels"]+[f"deklaag_{y}" for y in years])
    for (w,s,hm),d in sorted(grid.items()):
        ys=sorted(d)
        lastType=None; nt=0
        for a,b in zip(ys,ys[1:]):
            if d[a][0]!=d[b][0]: lastType=b; nt+=1
        wr.writerow([w,s,f"{hm/10:.1f}",short.get(d.get(2026,("",))[0],d.get(2026,("",))[0]) if 2026 in d else "",ys[0],lastType or "",nt]+[short.get(d[y][0],d[y][0]) if y in d else "" for y in years])
print(len(grid))
