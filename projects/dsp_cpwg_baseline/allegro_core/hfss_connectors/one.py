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
import math,shutil
LOG="one.txt"
def group(n,ns=[],comp=""):
 g=e.CreateGroup(["NAME:GroupParameter","ParentGroupID:=","Model","Parts:=",",".join(ns),"SubmodelInstances:=",comp,"Groups:=",""])
 e.ChangeProperty(["NAME:AllTabs",["NAME:Attributes",["NAME:PropServers",g],["NAME:ChangedProps",["NAME:Name","Value:=",n]]]])
 log("group",n,len(ns),comp)
def solids():return set(e.GetObjectsInGroup("Solids"))
def selection(ns):return ["NAME:Selections","Selections:=",",".join(ns),"NewPartsModelFlag:=","Model"]
def mm(x):return "%.12fmm"%x
def img(n):
 try:
  e.FitAll()
  e.ExportModelImageToFile(path(n+".png"),1350,1050,["NAME:SaveImageParams","ShowAxis:=","False","ShowGrid:=","False","ShowRuler:=","False","ShowRegion:=","False","Selections:=","","FieldPlotSelections:=","none","Orientation:=","iso"])
 except:log(traceback.format_exc())
import json
def check():
 ns=solids()
 log("solids",len(ns),[n for n in ns if "VISIBLE" in n])
 assert len(ns)==51 and not any("J21" in n for n in ns)
 for mat,num in [("J20_Brass",1),("J20_BeCu",32),("J20_PEEK",16)]:
  items=list(e.GetObjectsByMaterial(mat))
  log(mat,len(items))
  assert len(items)==num
 for n in ns:
  if "Inner" in n:
   b=map(float,e.GetObjectBoundingBox(n))
   assert abs(b[2]-.586999958)<.0001 and abs(b[5]-6.686999958)<.0001
try:
 p=d.OpenProject(path("DSP_Three_Connectors.aedt"))
 old="Connectors_J15_J20_J21"
 des=p.SetActiveDesign(old)
 e=des.SetActiveEditor("3D Modeler")
 prev=[n for n in solids() if n.startswith(("J20_","J21_"))]
 log("replace",len(prev))
 assert len(prev)==390
 e.Ungroup(["Groups:=",["J20_RF_TH50J16","J21_RF_TH50J16"]])
 e.Delete(selection(prev))
 dest="Connectors_J15_J20"
 des.RenameDesignInstance(old,dest)
 dm=p.GetDefinitionManager()
 for mat,props in [("J20_Brass",["conductivity:=","15000000"]),("J20_BeCu",["conductivity:=","12760000"]),("J20_PEEK",["permittivity:=","3.2","dielectric_loss_tangent:=","0.0013"])]:
  dm.AddMaterial(["NAME:"+mat,"CoordinateSystemType:=","Cartesian","BulkOrSurfaceType:=",1,["NAME:PhysicsTypes","set:=",["Electromagnetic"]]]+props)
 for f,mat,grp,col,t in [("J20_Brass","J20_Brass","Housing",[183,143,68],.6),("J20_Sleeve","J20_BeCu","Outer",[174,116,70],.6),("J20_PEEK","J20_PEEK","Insulator",[163,208,234],.75),("RF_Inner","J20_BeCu","Inner",[249,160,38],0)]:
  before=solids()
  step(e,f+".step")
  ns=sorted(solids()-before)
  log(f,len(ns),ns[:1])
  assert len(ns)==(1 if grp=="Housing" else 16)
  e.AssignMaterial(selection(ns),["NAME:Attributes","MaterialValue:=",'"'+mat+'"',"SolveInside:=",grp=="Insulator"])
  e.ChangeProperty(["NAME:AllTabs",["NAME:Geometry3DAttributeTab",["NAME:PropServers"]+ns,["NAME:ChangedProps",["NAME:Color","R:=",col[0],"G:=",col[1],"B:=",col[2]],["NAME:Transparent","Value:=",str(t)]]]])
  group("J20_"+grp,ns)
  if grp=="Inner":
   for n in ns:log("center",n,list(e.GetObjectBoundingBox(n)))
 check()
 e.FitAll()
 out="DSP_J15_J20_Materials.aedt"
 p.SaveAs(path(out),False)
 log("saved")
 d.CloseProject(p.GetName())
 p=d.OpenProject(path(out))
 des=p.SetActiveDesign(dest)
 e=des.SetActiveEditor("3D Modeler")
 check()
 log("reopened",list(p.GetTopDesignList()))
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-4:])
