import skrf as rf,numpy as np,csv,re
from pathlib import Path
def db(v):return 20*np.log10(max(1e-15,abs(v)))
def row(name,A,i,j):
 return [name,db(A[i,i]),db(A[j,i]),db(A[i,j]),db(A[j,j]),np.angle(A[j,i],deg=True)]
def write(fn,H,rows):
 with open(fn+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(H);w.writerows(rows)
def load(fn):
 n=rf.Network(fn)
 assert len(n.f)==1 and abs(n.f[0]-28e9)<1 and np.allclose(n.z0,50)
 ports=re.findall(r'!\s*Port\[\d+\]\s*=\s*(\S+)',Path(fn).read_text())
 s=n.s[0]
 assert len(ports)==len(s)
 print(fn,'reciprocity',np.max(abs(s-s.T)),'sigma max',np.linalg.svd(s,compute_uv=False).max())
 return ports,s
H=['channel','S11_dB','S21_dB','S12_dB','S22_dB','S21_deg']
p,s=load('J20_28GHz.s2p')
print(row('single',s,0,1))
if not Path('J20_Array28.s32p').exists():quit()
p,S=load('J20_Array28.s32p')
mapping=list(csv.DictReader(open('J20_ports.csv',encoding='utf-8-sig')))
singles=[];pairs=[];T=[];xt=[]
for m in mapping:
 i,j=p.index(m['port A']),p.index(m['port B'])
 singles.append(row(m['PCB net'],S,i,j))
 for k in range(32):
  if k!=i and k!=j:xt.append([p[i],p[k],db(S[k,i])])
for d in range(8):
 for side in ['port A','port B']:
  v=np.zeros(32)
  for pol,sign in [('P',1),('N',-1)]:
   m=next(m for m in mapping if m['PCB net']=='CL%d_I%s'%(d,pol))
   v[p.index(m[side])]=sign/np.sqrt(2)
  T.append(v)
T=np.array(T)
D=T@S@T.T
C=np.abs(T)@S@T.T
for i in range(0,16,2):
 pairs.append(row('CL%d_I'%(i//2),D,i,i+1)+[db(C[i+1,i]),max(db(D[k,i]) for k in range(16) if k//2!=i//2)])
write('J20_single_ended',H,singles)
write('J20_differential',['pair','Sdd11_dB','Sdd21_dB','Sdd12_dB','Sdd22_dB','Sdd21_deg','Scd21_dB','max_other_pair_dB'],pairs)
write('J20_xtalk',['from','to','dB'],sorted(xt,key=lambda r:-r[2]))
for a in [singles,pairs]:
 print(a[0])
 print('S11/S21/S22',[(min(r[i] for r in a),max(r[i] for r in a)) for i in [1,2,4]])
print('largest coupling',max(xt,key=lambda r:r[2]))
