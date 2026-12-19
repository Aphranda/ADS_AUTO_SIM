from route import *
from collections import Counter,defaultdict
from scipy.spatial import cKDTree
row,sheets,boundaries=json.loads((base/'inventory.json').read_text())
print('SOLIDS',len(row),'SHEETS',len(sheets))
assert len(row)==4498
levels={(1.002,1.037):'TOP',(.84,.875):'L2_GND',(.605,.64):'L3_GND',(.443,.478):'L4_ART',(0,.035):'BOTTOM'}
def center(bb):return tuple((bb[i]+bb[i+3])/2 for i in [0,1])
def zpair(bb):return tuple(round(bb[i],4) for i in (2,5))
def coords(v):return (float(v['x_mm']),float(v['y_mm']))
tree=cKDTree([coords(v) for v in vias])
parts=defaultdict(list)
for n,bb in row.items():
    if n.startswith('via_'):
        dist,ix=tree.query(center(bb))
        assert dist<.00001,(n,bb,dist)
        parts[coords(vias[ix])].append(n)
allpos=Counter(coords(v) for v in vias)
assert Counter({p:len(ns) for p,ns in parts.items()})==allpos
retain={coords(v) for v in vias if v['keep']}
keepvia={n for loc,ns in parts.items() if loc in retain for n in ns}
signal={'via_3715','via_3716','via_436','via_437'}
assert signal<=keepvia and len(keepvia)==378
pins={n for n,x,y,c in D['g'] if sh.Point(x,y).distance(trace)<=3}|{'D1','D2'}
assert {'C1','D3'}<=pins
pads=cKDTree([dsp[n] for n in sorted(dsp)])
targets=sorted(dsp)
cu={'TOP_L37','TOP_L30','TOP_L3','TOP_L107','L4_ART_L26','L4_ART_L31'}
routes=rows(h/'HFSS_paths.csv')
allcu={r[k] for r in routes for k in ('end1','end2','inner_trace') if r[k]}
assert cu<=allcu<=set(row)
remove=set()
kinds=Counter()
keepballs={}
other=[]
for n,bb in row.items():
    if n.startswith('via_'):
        if n not in keepvia:remove.add(n)
        continue
    if n in allcu:
        if n not in cu:remove.add(n)
        continue
    if n.startswith('KEEP_'):continue
    if n.startswith('OpenCASCADE'):
        if zpair(bb) in [(1.037,1.237),(1.237,1.262)]:
            dist,ix=pads.query(center(bb))
            assert dist<1e-5
            if targets[ix] not in pins:remove.add(n)
            else:keepballs[n]=targets[ix]
            kinds['balls and lands']+=1
        else:
            kinds['RF']+=1
            remove.add(n)
        continue
    other.append(n)
print(kinds,'retained',len(keepballs),'remaining',len(row)-len(remove),'other',other)
print('sheets',sheets[:5],sheets[-5:])
ports={'MCB_TX1N','MCB_TX1P','DSPPORT_D1','DSPPORT_D2'}
print('boundary names',boundaries[:10],boundaries[-6:])
assert len(keepballs)==2*len(pins) and kinds['RF']==98
assert len(sheets)==160 and ports<=set(sheets)
bn=[n for n,t in zip(boundaries[::2],boundaries[1::2]) if t=='Lumped RLC']
assert len(bn)==156 and set(sheets)-ports=={('AC_'+n if n.startswith('C') else n[5:]) for n in bn}
plan=dict(remove=sorted(remove),keep=sorted(set(row)-remove),ports=sorted(ports),sheets=sorted(set(sheets)-ports),loads=bn,
          kept_vias=sorted(keepvia),kept_ball_names=sorted(pins),ball_parts=keepballs)
(base/'plan.json').write_text(json.dumps(plan,indent=2))
plan["links"]={n.replace("U5_","DSPPORT_"):[a,c] for n,a,c,w,ref in json.loads((h/'launch.json').read_text()) if n.replace("U5_","DSPPORT_") in ports}
plan["dsp"]=[s for s in D['u']+D['g'] if s[0] in pins]
plan["signals"]=[[float(v["x_mm"]),float(v["y_mm"]),v["top"],v["via"],v["bottom"]] for v in rows(h/"hfss_vias.csv") if v["net"] in nets]
plan["contacts"]=[]
for line in (h/'original_pins.txt').read_text().splitlines():
    r=line.strip().replace('"','').split('|')
    if r[:2]==['P','J15'] and r[3] in ('GND',*nets):
        x,y=[float(n)*.0254 for n in r[4].strip('()').split()]
        c={'GND':'TOP_L1','D1_RX1_OUT+':'TOP_L37','D1_RX1_OUT-':'TOP_L3'}[r[3]]
        plan["contacts"].append([r[2],x,y,c])
assert list(map(len,[plan[k] for k in ['links','dsp','signals','contacts']]))==[4,51,4,22]
(base/'plan.json').write_text(json.dumps(plan,indent=2))
