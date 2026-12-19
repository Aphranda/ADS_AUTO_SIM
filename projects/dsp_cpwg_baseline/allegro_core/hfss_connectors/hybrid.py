import gmsh,math,json
gmsh.initialize()
gmsh.option.setNumber('General.Terminal',0)
m=gmsh.model.occ
def box(x,y,z,a,b,c):return [(3,m.addBox(x,y,z,a,b,c))]
def mass(parts):return sum(m.getMass(*a) for a in parts)
def fuse(parts):
 if len(parts)==1:return parts
 return m.fuse(parts[:1],parts[1:])[0]
kinds=['Brass','PEEK','Outer','Inner']
G,P,O,I=[m.importShapes(s+'.step') for s in ['J20_Brass','Ready_PEEK','J20_Sleeve','RF_Inner']]
for k,group in zip(kinds,[G,P,O,I]):
 print(k,len(group),mass(group),flush=True)
for a,b in [(I,P),(I,O),(I,G),(P,O),(P,G),(O,G)]:
 t=m.intersect(a,b,removeObject=False,removeTool=False)[0]
 print('common',len(a),len(b),len(t),mass(t),flush=True)
 if t:m.remove(t,recursive=True)
ground=fuse(G+O)
print('ground',len(ground),[mass([q]) for q in ground],flush=True)
print('total metal',len(fuse(ground+I)),flush=True)
gmsh.finalize()
