import gmsh, math,re
gmsh.initialize()
gmsh.option.setNumber("General.Terminal",0)
m=gmsh.model.occ
pins=open("original_pins.txt",errors="ignore").read()
for ref,a in [('J20',45),('J21',-45)]:
 def xy(prefix):
  return [float(x)*.0254 for x in re.search('^'+prefix+r'.*?\(([-.\d]+) ([-.\d]+)\)',pins,re.M).groups()]
 cx,cy=xy('S[|]"'+ref+'"')
 angle=math.radians(a)
 for i,kind in enumerate(['Brass','PEEK','Sleeve','Pin']):
  gmsh.clear()
  bodies=m.importShapes('TH_HFSS.step')
  base=[bodies.pop(i)]
  m.remove(bodies,recursive=True)
  m.translate(base,9.03644697681332,3.14799547153661,-34.9)
  m.rotate(base,0,0,0,1,0,0,math.pi/2)
  if not i: base=m.intersect(base,[(3,m.addBox(-2,-2,-1,4,5,10))])[0]
  group=[]
  for n in range(1,17):
   x,y=(18-n*4,2) if n<=8 else (-14+4*(n-9),-2)
   tx,ty=xy('P[|]"'+ref+'"[|]"'+str(n)+'"')
   assert math.hypot(cx+x*math.cos(angle)-y*math.sin(angle)-tx,cy+x*math.sin(angle)+y*math.cos(angle)-ty)<.0004
   v=m.copy(base)
   if y<0:m.rotate(v,0,0,0,0,0,1,math.pi)
   m.translate(v,x,y,0)
   group+=v
  m.remove(base,recursive=True)
  if not i: group=m.fuse(group[:1],group[1:])[0]
  assert len(group)==(16 if i else 1)
  m.rotate(group,0,0,0,0,0,1,angle)
  m.translate(group,cx,cy,.04082677*25.4)
  m.synchronize()
  print(ref,kind,len(group),gmsh.model.getBoundingBox(-1,-1))
  gmsh.write(ref+'_'+kind+'.step')
gmsh.finalize()
