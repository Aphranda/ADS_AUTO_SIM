# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\allegro_core\hfss_connectors"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
def osfp(e,cs="Global"):
 return e.Insert3DComponent(["NAME:InsertComponentData","TargetCS:=",cs,"ComponentFile:=",path("OSFP.a3dcomp"),"IsLocal:=",False,"UniqueIdentifier:=","",["NAME:InstanceParameters","GeometryParameters:=","","MaterialParameters:=","","DesignParameters:=",""],"Password:=",""])
def step(e,file):
 e.Import(["NAME:NativeBodyParameters","HealOption:=",0,"Options:=","-1","FileType:=","UnRecognized","MaxStitchTol:=",-1,"ImportFreeSurfaces:=",False,"GroupByAssembly:=",False,"CreateGroup:=",False,"MergeFacesAngle:=",-1,"PointCoincidenceTol:=",1e-6,"CreateLightweightPart:=",False,"ImportMaterialNames:=",False,"SeparateDisjointLumps:=",True,"SourceFile:=",path(file),"STLFileUnit:=","Auto"])
import json
LOG="readbase.txt"
def sel(ns):return ["NAME:Selections","Selections:=",",".join(ns)]
def parts():return set(e.GetObjectsInGroup("Solids"))
def comp():
 return [i for k in e.Get3DComponentDefinitionNames() for i in e.Get3DComponentInstanceNames(k)]
def bbox(n):return list(map(float,e.GetObjectBoundingBox(n)))
def mm(x):return "%.12fmm"%x
def group(n,ns,inst):
 g=e.CreateGroup(["NAME:GroupParameter","ParentGroupID:=","Model","Parts:=",",".join(ns),"SubmodelInstances:=",inst,"Groups:=",""])
 e.ChangeProperty(["NAME:AllTabs",["NAME:Attributes",["NAME:PropServers",g],["NAME:ChangedProps",["NAME:Name","Value:=",n]]]])
import hashlib
try:
 p=d.OpenProject(path("ReadBase.aedt"))
 des=p.SetActiveDesign("HFSSDesign1")
 e=des.SetActiveEditor("3D Modeler")
 bd=des.GetModule("BoundarySetup")
 allp=parts()
 log("board",len(allp),len(comp()),list(bd.GetExcitations()),list(bd.GetBoundaries()).count("Lumped RLC"),len([n for n in allp if n.startswith("via_")]))
 assert len(comp())==1 and len(allp)==4498
 cfg=des.GetChildObject("Design Settings")
 log("readback",[(k,cfg.GetPropValue(k)) for k in ["MaterialOverride","EntityChecks","SkipIntersection","IgnoreUnclassified","DesignValidations"]])
 assert cfg.GetPropValue("MaterialOverride") and not cfg.GetPropValue("SkipIntersection")
 log("balls",len(list(e.GetObjectsByMaterial("Solder Lead-Free Sn-3.5Ag-0.7Cu"))))
 vis=list(e.Get3DComponentPartNames(comp()[0]))
 for n in vis:
  vs=sorted([tuple(round(float(x),6) for x in e.GetVertexPosition(v)) for v in e.GetVertexIDsFromObject(n)])
  log(n,len(vs),hashlib.sha256(repr(vs)).hexdigest(),bbox(n))
 raw=json.load(open(path("opt.json")))
 mcb=[n for n,k,m,b in raw if k=="Solids" and float(b[1])>9]
 hcb=[n for n,k,m,b in raw if k=="Solids" and float(b[1])<6.6]
 log("mcb",len(set(mcb)&allp),"hcb",len(set(hcb)&allp))
 errors=[]
 for n,k,m,b in raw:
  if n not in mcb:continue
  x,y,z,X,Y,Z=map(float,b)
  want=[z+43.7797319884,x+8.78603661594151,y-5.58314665885758,Z+43.7797319884,X+8.78603661594151,Y-5.58314665885758]
  if max(abs(i-j) for i,j in zip(want,bbox(n)))>1e-5:errors.append(n)
 log("transform_errors",errors)
 def at(x,y,z):
  return [s for s in e.GetBodyNamesByPosition(["NAME:Parameters","XPosition:=",mm(x),"YPosition:=",mm(y),"ZPosition:=",mm(z)]) if s not in ["Domain","TOP_t_fill"]]
 hits=0
 for line in open(path("original_pins.txt")):
  a=line.strip().replace('"','').split('|')
  if a[0]!='P' or a[1]!='J15' or not a[2].isdigit() or not (a[3].startswith("D1_") or a[3]=="GND"):continue
  x,y=[float(v)*.0254 for v in a[4].strip("()").split()]
  below,above=at(x,y,1.025),at(x,y,1.047)
  if not below or not any("terminal_VISIBLE" in n for n in above) or (a[3]=="GND")!=("TOP_L1" in below):log("contact_issue",a[2],below,above)
  else:hits+=1
 log("hits",hits)
 D=json.load(open(path("features.json")))
 for pn,x,y,cu in D["u"]+D["g"]:
  a,t,q=at(x,y,1.025),at(x,y,1.14),at(x,y,1.2495)
  if a!=[cu] or len(t)!=1 or len(q)!=1:log("U5 issue",pn,a,t,q)
 log("U5done")
 for n,a,c,w,g in json.load(open(path("launch.json"))):
  if not n.startswith("U5_"):continue
  l=at(*[x+(x-y)*.02 for x,y in zip(a,c)])
  r=at(*[y+(y-x)*.02 for x,y in zip(a,c)])
  if len(l)!=1 or len(r)!=1 or l==r:log("pin issue",n,l,r)
 log("ports checked")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-3:])
