from pathlib import Path
import csv, json, math
import shapely as sh
from tools.layout.allegro_routes import centerline
base=Path(__file__).resolve().parent
h=base.parent
board=h.parent/'workflows/20261218_223702_584313/rect'
def rows(f):
    with open(f,encoding="utf-8-sig") as stream:return list(csv.DictReader(stream))
nets={'D1_RX1_OUT+','D1_RX1_OUT-'}
curves=[]
for line in (board/'model.out').read_text(encoding='latin1').splitlines():
    r=line.split('!')
    if len(r)<19 or r[0]!='S' or r[4] not in nets or r[18]!='CONNECT':continue
    assert r[1]=='mils' and r[7] in ('ARC','LINE')
    mm=lambda i:float(r[i])*.0254
    seg={'end_mm':[mm(11),mm(12)]}
    if r[7]=='ARC':
        seg.update(center_mm=[mm(13),mm(14)],radius_mm=mm(15),clockwise=r[17]=='CLOCKWISE')
    curves.append(sh.LineString(centerline([mm(9),mm(10)],[seg])).buffer(mm(16 if r[7]=='ARC' else 13)/2))
jgrounds=[]
for line in (h/'original_pins.txt').read_text().splitlines():
    r=line.strip().replace('"','').split('|')
    if r[:2]==['P','J15'] and r[3] in ('GND',*nets):
        x,y=[float(n)*.0254 for n in r[4].strip('()').split()]
        if r[3]=='GND':jgrounds.append(sh.Point(x,y))
        else:curves.append(sh.box(x-.15,y-.60,x+.15,y+.60))
D=json.loads((h/'features.json').read_text())
dsp={n:(x,y) for n,x,y,c in D['u']+D['g']}
for name in ['D2','D1','D3','C1']:curves.append(sh.Point(*dsp[name]).buffer(.16))
for name,a,c,w,ref in json.loads((h/'launch.json').read_text()):
    if name in ('MCB_TX1N','MCB_TX1P','U5_D1','U5_D2'):curves.append(sh.Point(*a[:2]).buffer(.08))
trace=sh.union_all(curves)
ground=sh.union_all(jgrounds)
assert len(jgrounds)==20 and trace.area>5
vias=rows(board/'readback.csv')
for v in vias:
    pt=sh.Point(float(v['x_mm']),float(v['y_mm']))
    v.update(distance_mm=round(trace.distance(pt),6),ground_pin_mm=round(ground.distance(pt),6))
    v['keep']=v['net'] in nets or (v['net']=='GND' and (v['distance_mm']<=3 or v['ground_pin_mm']<=1.5))
assert sum(v['net'] in nets for v in vias)==4 and len(vias)==3317
for margin in [1,2,3,5]:
    print('GND within',margin,'mm, plus J15 GND',sum(v['net']=='GND' and (v['distance_mm']<=margin or v['ground_pin_mm']<=1.5) for v in vias))
print('Route extent',trace.bounds,'area',trace.area)
print('DSP ground balls',len([n for n,x,y,c in D['g'] if sh.Point(x,y).distance(trace)<=3]))
if __name__=='__main__':
    with open(base/'via_selection.csv','w',newline='') as f:
        w=csv.DictWriter(f,list(vias[0]))
        w.writeheader()
        w.writerows(vias)
    (base/'trace.geojson').write_text(sh.to_geojson(trace))
