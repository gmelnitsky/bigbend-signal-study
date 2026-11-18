import xml.etree.ElementTree as ET, math, sys, glob, collections
D=sys.argv[1]
nodes={};ntags={};ways={}
for f in sorted(glob.glob(D+'/t*.osm')):
    r=ET.parse(f).getroot()
    for n in r.iter('node'):
        nodes[n.get('id')]=(float(n.get('lat')),float(n.get('lon')))
        t={x.get('k'):x.get('v') for x in n.findall('tag')}
        if t: ntags[n.get('id')]=t
    for w in r.iter('way'):
        t={x.get('k'):x.get('v') for x in w.findall('tag')}
        if 'highway' in t: ways[w.get('id')]=([x.get('ref') for x in w.findall('nd')],t)
def dist(a,b):
    R=6371000;x=math.radians(b[1]-a[1])*math.cos(math.radians((a[0]+b[0])/2));y=math.radians(b[0]-a[0]);return R*math.hypot(x,y)
nw=collections.defaultdict(set)
for w,(nds,t) in ways.items():
    for n in nds: nw[n].add(w)
SKIP={'footway','cycleway','path','service','steps','pedestrian'}
for corr,sortkey in [('Big Bend Boulevard',lambda r:-r[1][0]),('Forsyth Boulevard',lambda r:r[1][1])]:
    cw=[w for w,(nds,t) in ways.items() if corr in (t.get('name') or '') and t['highway'] not in SKIP]
    cn=[n for w in cw for n in ways[w][0] if n in nodes]
    sig=[]
    for s,t in ntags.items():
        if t.get('highway')!='traffic_signals' or s not in nodes: continue
        p=nodes[s]
        if min(dist(p,nodes[n]) for n in cn)>35: continue
        names=set()
        for n2 in [n for n in nw if n in nodes and dist(p,nodes[n])<30]:
            for w in nw[n2]:
                tt=ways[w][1]
                if tt['highway'] in SKIP: continue
                nm=tt.get('name')
                if nm and corr not in nm: names.add(nm)
        sig.append((s,p,names))
    sig.sort(key=sortkey)
    # merge signal nodes within 40m (dual carriageway / same intersection)
    groups=[]
    for s in sig:
        if groups and dist(groups[-1][-1][1],s[1])<40: groups[-1].append(s)
        else: groups.append([s])
    print('\n=====',corr,'('+('N->S' if 'Big' in corr else 'W->E')+')')
    prev=None
    for g in groups:
        lat=sum(x[1][0] for x in g)/len(g);lon=sum(x[1][1] for x in g)/len(g)
        names=sorted(set().union(*[x[2] for x in g])) or ['(unnamed)']
        d='' if prev is None else f'  <- {dist(prev,(lat,lon)):.0f} m from previous'
        print(f'{"/".join(names):45s} {lat:.5f},{lon:.5f}{d}')
        if prev is not None:
            mid=((prev[0]+lat)/2,(prev[1]+lon)/2)
            best=min(((min(dist(mid,nodes[n]) for n in ways[w][0] if n in nodes),w) for w in cw),key=lambda x:x[0])[1]
            t=ways[best][1]
            print(f'     segment: name={t.get("name")} lanes={t.get("lanes")} fwd={t.get("lanes:forward")} bwd={t.get("lanes:backward")} turn:lanes={t.get("turn:lanes:forward") or t.get("turn:lanes")} maxspeed={t.get("maxspeed")} oneway={t.get("oneway")}')
        prev=(lat,lon)
