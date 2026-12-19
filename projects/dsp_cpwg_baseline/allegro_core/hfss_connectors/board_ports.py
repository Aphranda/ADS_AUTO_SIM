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
LOG="board_ports.txt"
def sel(n):return ["NAME:Selections","Selections:=",n]
def mm(x):return "%.12fmm"%x
def solids():return set(e.GetObjectsInGroup("Solids"))
def circle(n,x,y,z,r):
 e.CreateCircle(["NAME:CircleParameters","IsCovered:=",True,"XCenter:=",mm(x),"YCenter:=",mm(y),"ZCenter:=",mm(z),"Radius:=",mm(r),"WhichAxis:=","Z","NumSegments:=","0"],["NAME:Attributes","Name:=",n])
def port(n,x,y,z,r,R):
 circle(n,x,y,z,R)
 circle("Cut"+n,x,y,z,r)
 e.Subtract(["NAME:Selections","Blank Parts:=",n,"Tool Parts:=","Cut"+n],["NAME:SubtractParameters","KeepOriginals:=",False])
 b.AssignLumpedPort(["NAME:"+n,"Objects:=",[n],"DoDeembed:=",False,"RenormalizeAllTerminals:=",True,["NAME:Modes",["NAME:Mode1","ModeNum:=",1,"UseIntLine:=",True,["NAME:IntLine","Start:=",[mm(x+r),mm(y),mm(z)],"End:=",[mm(x+R),mm(y),mm(z)]],"AlignmentGroup:=",0,"CharImp:=","Zpi","RenormImp:=","50ohm"]],"ShowReporterFilter:=",False,"ReporterFilter:=",[True],"Impedance:=","50ohm"])

def group(n,ns=[],comp=""):
 g=e.CreateGroup(["NAME:GroupParameter","ParentGroupID:=","Model","Parts:=",",".join(ns),"SubmodelInstances:=",comp,"Groups:=",""])
 e.ChangeProperty(["NAME:AllTabs",["NAME:Attributes",["NAME:PropServers",g],["NAME:ChangedProps",["NAME:Name","Value:=",n]]]])
 log("group",n,len(ns),comp)
import math
def at(x,y,z):
 return [s for s in e.GetBodyNamesByPosition(["NAME:Parameters","XPosition:=",mm(x),"YPosition:=",mm(y),"ZPosition:=",mm(z)]) if s not in ["Domain","TOP_t_fill"]]
def summary():
 ex=list(b.GetExcitations())
 ns=solids()
 log("review",des.GetSolutionType(),len(ns),sum(n.startswith("via_") for n in ns),list(b.GetBoundaries()).count("Lumped RLC"),ex)
 assert len(ns)==3608 and len(ex)==64 and list(b.GetBoundaries()).count("Lumped RLC")==32
try:
 p=d.OpenProject(path("DSP_J15_J20_Materials.aedt"))
 des=p.SetActiveDesign("HFSSDesign1")
 des.SetSolutionType("DrivenModal")
 e=des.SetActiveEditor("3D Modeler")
 b=des.GetModule("BoundarySetup")
 log("mode",des.GetSolutionType(),list(b.GetBoundaries()).count("Lumped RLC"))
 assert "Modal" in des.GetSolutionType() and list(b.GetBoundaries()).count("Lumped RLC")==32
 old=[n for n in solids() if n.startswith("OpenCASCADE")]
 assert len(old)==98
 e.Delete(sel(",".join(old)))
 z0=1.036999958
 expected=json.load(open(path("features.json")))["th"]
 records=[]
 for ref,angle,cx,cy in [("J20",45,1171.1*.0254,2489.94*.0254),("J21",-45,2883.15*.0254,2489.99*.0254)]:
  sets={}
  allparts=[]
  for kind,mat in [("Brass","J20_Brass"),("PEEK","J20_PEEK"),("Sleeve","J20_BeCu"),("Seated","J20_BeCu")]:
   before=solids()
   step(e,ref+"_"+kind+".step")
   ns=sorted(solids()-before)
   assert len(ns)==(1 if kind=="Brass" else 16)
   e.AssignMaterial(sel(",".join(ns)),["NAME:Attributes","MaterialValue:=",'"'+mat+'"',"SolveInside:=",mat=="J20_PEEK"])
   sets[kind]=ns
   allparts+=ns
  group(ref+"_RF_Installed",allparts)
  c=math.cos(math.radians(angle));s=math.sin(math.radians(angle))
  for i in range(1,17):
   a,h=(18-i*4,2) if i<=8 else (-14+4*(i-9),-2)
   x=cx+a*c-h*s;y=cy+a*s+h*c
   n=ref+"_RF_%02d"%i
   copper=next(r[4] for r in expected if r[0]==ref and int(r[1])==i)
   records.append([n,x,y,copper,sets["Seated"],sets["Sleeve"]])
   port(n,x,y,z0+4.4,.18,.84)
   if i%4==0:log("port",n)
 summary()
 p.SaveAs(path("DSP_RF_Ports.aedt"),False)
 log("saved")
 for n,x,y,cu,cores,shields in records:
  a=at(x,y,1.025);t=at(x,y,z0+.005);q=at(x,y,z0+4.39);r=at(x+.88,y,z0+4.39)
  ok=a==[cu] and t==q and len(t)==1 and t[0] in cores and len(r)==1 and r[0] in shields
  log("contact",n,ok,a,t,q,r)
 log("done")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-4:])
