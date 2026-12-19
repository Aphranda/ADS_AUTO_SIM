from pathlib import Path
import json, csv,math,re,sys
import numpy as np
import skrf as rf
from scipy.optimize import linear_sum_assignment
def db(x):return 20*np.log10(np.maximum(1.e-16,np.abs(x)))
rows=list(csv.reader(open('port_map.csv',encoding='utf-8-sig')))[1:]
settings={n.replace('U5_','DSPPORT_'):[a,c] for n,a,c,w,g in json.load(open('launch.json'))}
for n,i,net,cu,R,x,y,z in list(csv.reader(open('board_rf_ports.csv',encoding='utf-8-sig')))[1:]:
 x,y,z=map(float,[x,y,z])
 settings[n]=[[x+.18,y,z],[x+.84,y,z]]
assert len(settings)==128
f=Path(sys.argv[1] if len(sys.argv)>1 else 'Master_1GHz.s128p')
measured=f.is_file()
D=['DSPPORT_'+r[9] for r in rows]
remote=sorted(set(settings)-set(D))
def expected(r):
 if r[2]=='J15':
  s=r[4].split('_')[1]
  return 'MCB_'+('RX' if s.startswith('TX') else 'TX')+s[-1]+('N' if r[1]=='P' else 'P')
 return r[2]+'_RF_%02d'%int(r[3])
B=[expected(r) for r in rows]
assert set(remote)==set(B)
report=[]
if measured:
 n=rf.Network(str(f))
 p=[v.split(':')[0] for v in re.findall(r'!\s*Port\[\d+\]\s*=\s*(\S+)',f.read_text())]
 assert len(p)==128 and set(p)==set(settings),(len(p),set(p)-set(settings))
 assert len(n.f)==1 and abs(n.f[0]-1e9)<1 and np.allclose(n.z0,50)
 S=n.s[0]
 print('reciprocity',np.max(abs(S-S.T)),'sigma_max',np.linalg.svd(S,compute_uv=False).max())
 A=db(S[np.ix_([p.index(i) for i in D],[p.index(i) for i in remote])])
 k,L=linear_sum_assignment(-A)
 for i,j in zip(k,L):
  d=D[i];port=remote[j];gap=A[i,j]-np.max(np.delete(A[i],j))
  report.append([rows[i][0],rows[i][1],d,port,B[i],round(A[i,j],5),round(db(S[p.index(d),p.index(d)]),5),round(gap,3)])
  if B[i]!=port or gap<10 or A[i,j]<-6:print('check',report[-1])
 with open('diagnose_1GHz.csv','w',newline='') as h:
  w=csv.writer(h);w.writerow(['pair','polarity','DSP','measured','predicted','S21_dB','S11_dB','dominance_dB']);w.writerows(report)
 if not all(v[-1]>10 and v[-3]>-6 for v in report):raise ValueError('Inspect weak connections')
 assert all(row[3]==row[4] or row[3].startswith('MCB_') and row[4].startswith('MCB_') for row in report)
 B=[r[3] for r in report]
 print('verified connections',len(report))
pairs={}
for r,d,n in zip(rows,D,B):
 a=pairs.setdefault(r[0],[[],[]]);a[0].append(d);a[1].append(n)
assert all(len(v[0])==2 and len(v[1])==2 for v in pairs.values()) and len(pairs)==32
out=Path('Server') if measured else Path('Staging')
out.mkdir(exist_ok=True)
json.dump(dict(settings=settings,pairs=pairs,verified=measured),open(out/'ports.json','w'),indent=2)
with open(out/'pairs.csv','w',newline='',encoding='utf-8-sig') as h:
 w=csv.writer(h);w.writerow(['pair','DSP_P','DSP_N','Remote_P','Remote_N','Cap_P','Cap_N'])
 for k,(a,b) in pairs.items():w.writerow([k,*a,*b,*[r[7] for r in rows if r[0]==k]])
if measured:
 T=[]
 for a,b in pairs.values():
  for pair in [a,b]:
   v=np.zeros(128);v[p.index(pair[0])]=1/np.sqrt(2);v[p.index(pair[1])]=-1/np.sqrt(2);T.append(v)
 T=np.array(T);M=db(T@S@T.T)
 with open(out/'1GHz_differential.csv','w',newline='') as h:
  w=csv.writer(h);w.writerow(['pair','SDD11','SDD21','SDD12','SDD22','maxNEXT','maxFEXT'])
  for i,k in enumerate(pairs):
   j=2*i;w.writerow([k,M[j,j],M[j+1,j],M[j,j+1],M[j+1,j+1],max(np.delete(M[::2,j],i)),max(np.delete(M[1::2,j],i))])
 print('sd21',np.diag(M[1::2,::2]).min(),np.diag(M[1::2,::2]).max())
