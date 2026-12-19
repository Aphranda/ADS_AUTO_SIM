from pathlib import Path
import sys,csv,re,math
import numpy as np
import skrf as rf
file=Path(sys.argv[1] if len(sys.argv)>1 else "RX1_1GHz.s4p")
n=rf.Network(str(file))
raw=file.read_text(errors="replace")
names={int(i)-1:s.split(":")[0] for i,s in re.findall(r"!\s*Port\[(\d+)\]\s*=\s*(\S+)",raw)}
assert len(names)==4 and n.s.shape==(1,4,4) and np.all(np.isfinite(n.s))
assert abs(n.f[0]-1e9)<1 and np.allclose(n.z0,50)
side=["MCB_TX1N","MCB_TX1P","DSPPORT_D2","DSPPORT_D1"]
ix=[next(i for i,v in names.items() if v==p) for p in side]
s=n.s[0][np.ix_(ix,ix)]
T=np.array([[1,-1,0,0],[0,0,1,-1],[1,1,0,0],[0,0,1,1]])/np.sqrt(2)
M=T@s@T.T
db=lambda v:20*np.log10(np.maximum(abs(v),1e-16))
print("Order",side,"1=MCB 2=DSP")
print("sigma_max",np.linalg.svd(s,compute_uv=False).max(),"reciprocity",np.max(abs(s-s.T)))
print("single-ended",db(s))
print("differential / common",db(M))
with file.with_suffix('.csv').open("w",newline="") as f:
 w=csv.writer(f);w.writerow(["freq_Hz","out","in","magnitude_dB","phase_deg"])
 for mat,labels in [(s,side),(M,['MCB_D','DSP_D','MCB_C','DSP_C'])]:
  for i,a in enumerate(labels):
   for j,b in enumerate(labels):
    w.writerow([n.f[0],a,b,db(mat[i,j]),np.angle(mat[i,j],deg=True)])
folder=file.with_suffix('.aedtresults')
for p in folder.rglob('*.EMConvData'):
 q=p.read_text(errors="ignore")
 print(p.name,re.findall(r'MaxMagDeltaS\(([^,]+)',q)[-1:],re.findall(r'PassNo=(\d+)',q)[-1:])
