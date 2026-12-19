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
LOG="master2log.txt"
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
def assign(n,a,bb):
 b.AssignLumpedPort(["NAME:"+n,"Objects:=",[n],"DoDeembed:=",False,"RenormalizeAllTerminals:=",True,["NAME:Modes",["NAME:Mode1","ModeNum:=",1,"UseIntLine:=",True,["NAME:IntLine","Start:=",map(mm,a),"End:=",map(mm,bb)],"AlignmentGroup:=",0,"CharImp:=","Zpi","RenormImp:=","50ohm"]],"ShowReporterFilter:=",False,"ReporterFilter:=",[True],"Impedance:=","50ohm"])
def launch(n,a,c,w):
 x,y,z=[min(u,v) for u,v in zip(a,c)]
 if n.startswith("MCB"):
  x-=w/2
  W,H,axis=abs(a[2]-c[2]),w,"Y"
 elif abs(a[0]-c[0])>.1:
  y-=w/2
  W,H,axis=abs(a[0]-c[0]),w,"Z"
 else:
  x-=w/2
  W,H,axis=w,abs(a[1]-c[1]),"Z"
 e.CreateRectangle(["NAME:RectangleParameters","IsCovered:=",True,"XStart:=",mm(x),"YStart:=",mm(y),"ZStart:=",mm(z),"Width:=",mm(W),"Height:=",mm(H),"WhichAxis:=",axis],["NAME:Attributes","Name:=",n])
 q=map(float,e.GetObjectBoundingBox(n))
 assert all(q[i]-.000001<=p[i]<=q[i+3]+.000001 for p in [a,c] for i in range(3)),(n,q,a,c)
 assign(n,a,c)
try:
 p=d.OpenProject(path("DSP_J15_MCB_RF.aedt"))
 des=p.SetActiveDesign("HFSSDesign1")
 for other in list(p.GetTopDesignList()):
  if other!="HFSSDesign1":p.DeleteDesign(other)
 des=p.SetActiveDesign("HFSSDesign1")
 e=des.SetActiveEditor("3D Modeler")
 b=des.GetModule("BoundarySetup")
 log("base",len(solids()),list(p.GetTopDesignList()))
 des.SetDesignSettings(["NAME:Design Settings Data","Allow Material Override:=",True,"Perform Minimal validation:=",False,"Port Validation Settings:=","Standard"],["NAME:Model Validation Settings","EntityCheckLevel:=","Strict","IgnoreUnclassifiedObjects:=",False,"SkipIntersectionChecks:=",False])
 cfg=des.GetChildObject("Design Settings")
 log("override",[(k,cfg.GetPropValue(k)) for k in ["MaterialOverride","SkipIntersection","EntityChecks","DesignValidations"]])
 assert cfg.GetPropValue("MaterialOverride") and not cfg.GetPropValue("SkipIntersection")
 for f,mat in [("DSP_Balls","Solder Lead-Free Sn-3.5Ag-0.7Cu"),("DSP_Lands","copper")]:
  before=solids()
  step(e,f+".step")
  ns=sorted(solids()-before)
  log(f,len(ns))
  assert len(ns)==384
  e.AssignMaterial(sel(",".join(ns)),["NAME:Attributes","MaterialValue:=",'"'+mat+'"',"SolveInside:=",False])
  log("material",e.GetPropertyValue("Geometry3DAttributeTab",ns[0],"Material"))
  group(f,ns)
 launches=json.load(open(path("launch.json")))
 for i,(n,a,c,w,ref) in enumerate(launches[64:]+launches[:64]):
  n=n.replace('U5_','DSPPORT_')
  launch(n,a,c,w)
  if i==31:p.SaveAs(path("Launch32.aedt"),False)
  if i%8==7:log("ports",i+1,n)
 ex=list(b.GetExcitations())
 log("model",len(solids()),len(ex)//2,list(b.GetBoundaries()).count("Lumped RLC"))
 assert len(ex)==256
 am=des.GetModule("AnalysisSetup")
 for st in list(am.GetSetups()):am.DeleteSetups([st])
 am.InsertSetup("HfssDriven",["NAME:Test1GHz","Frequency:=","1GHz","MaxDeltaS:=",0.035,"MaximumPasses:=",5,"MinimumPasses:=",2,"MinimumConvergedPasses:=",1,"PercentRefinement:=",15,"IsEnabled:=",True,"BasisOrder:=",1,"SaveRadFieldsOnly:=",False,"SaveAnyFields:=",False])
 p.SaveAs(path("Master_1GHz.aedt"),False)
 log("saved")
 for n,a,c,w,ref in launches:
  if n.startswith("MCB"):
   x,y,z=a
   t=1 if z>c[2] else -1
   log("mc",n,at(x,y+.01,z+.005*t),at(x,y+.01,c[2]-.004*t))
 log("analyze")
 des.Analyze("Test1GHz")
 log("analyzed",list(d.GetMessages("","",2))[-5:])
 p.Save()
 des.GetModule("Solutions").ExportNetworkData("",["Test1GHz : LastAdaptive"],3,path("Master_1GHz.s128p"),["All"],True,50,"S",-1,0,15,True,True,False)
 log("exported")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
