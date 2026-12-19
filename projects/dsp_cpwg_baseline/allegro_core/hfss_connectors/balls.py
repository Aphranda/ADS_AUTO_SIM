import math,gmsh,json,csv,ast
from scipy.optimize import linear_sum_assignment
import numpy as np
D=json.load(open('features.json'))
z=1.036999958
h=.2
r=.15
side=.15
t=.025
gmsh.initialize()
gmsh.option.setNumber("General.Terminal",0)
m=gmsh.model.occ
for k in ['Balls','Lands']:
 gmsh.clear()
 for n,x,y,cu in D['u']+D['g']:
  if k=='Balls':
   angle=math.asin(h/(2*r))
   m.addSphere(x,y,z+h/2,r,-1,-angle,angle)
  else:m.addBox(x-side/2,y-side/2,z+h,side,side,t)
 m.synchronize()
 print(k,len(m.getEntities(3)),m.getBoundingBox(*m.getEntities(3)[0]))
 gmsh.write('DSP_'+k+'.step')
gmsh.finalize()
C=np.array([[math.hypot(x-u,y-v) for _,u,v,_ in D['g']] for _,x,y,_ in D['u']])
A,B=linear_sum_assignment(C)
print('GND',max(C[A,B]))
ports=[]
for i,j in zip(A,B):
 n,x,y,cu=D['u'][i]
 g,u,v,_=D['g'][j]
 if C[i,j]>.501:
  g,u,v,_=D['g'][C[i].argmin()]
 assert min(abs(u-x),abs(v-y))<.00001
 Z=z+h+t/2
 if abs(u-x)>.1:
  d=math.copysign(1,u-x)
  a,b=[x+d*side/2,y,Z],[u-d*side/2,y,Z]
 else:
  d=math.copysign(1,v-y)
  a,b=[x,y+d*side/2,Z],[x,v-d*side/2,Z]
 ports.append(['U5_'+n,a,b,.08,g])
for l in open('mcb_ref2.txt').readlines()[5:]:
 n,mid,sig,ret,left,right=ast.literal_eval(l)
 assert sig==[n] and 'KEEP_137' in ret
 t0=next(q[3] for q in json.load(open('opt.json')) if q[0]==n)
 x=mid+43.7797319884;y=-8.64598474907678+8.78603661594151
 high=float(t0[1])>12
 a=12.1961590820986 if high else 11.2468079929014
 b=12.11921632 if high else 11.3237507548514
 ports.append([n.replace('KEEP_','MCB_'),[x,y,a-5.58314665885758],[x,y,b-5.58314665885758],.10,'KEEP_137'])
assert len(ports)==96
json.dump(ports,open('launch.json','w'))
print('created',len(ports))
