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
LOG="install_j15.txt"
def sel(ns):return ["NAME:Selections","Selections:=",",".join(ns)]
def parts():return set(e.GetObjectsInGroup("Solids"))
def comp():
 return [i for k in e.Get3DComponentDefinitionNames() for i in e.Get3DComponentInstanceNames(k)]
def bbox(n):return list(map(float,e.GetObjectBoundingBox(n)))
def mm(x):return "%.12fmm"%x
def group(n,ns,inst):
 g=e.CreateGroup(["NAME:GroupParameter","ParentGroupID:=","Model","Parts:=",",".join(ns),"SubmodelInstances:=",inst,"Groups:=",""])
 e.ChangeProperty(["NAME:AllTabs",["NAME:Attributes",["NAME:PropServers",g],["NAME:ChangedProps",["NAME:Name","Value:=",n]]]])
try:
 p=d.OpenProject(path("DSP_RF_Ports.aedt"))
 board="HFSSDesign1"
 des=p.SetActiveDesign(board)
 e=des.SetActiveEditor("3D Modeler")
 log("old",comp(),len(parts()))
 assert len(comp())==1
 e.Delete(sel(comp()))
 log("removed",comp(),len(parts()))
 assert len(parts())==3606
 raw=json.load(open(path("opt.json")))
 src=p.SetActiveDesign("sim_solve")
 e=src.SetActiveEditor("3D Modeler")
 mc=[n for n,k,m,b in raw if k=="Solids" and float(b[1])>9]
 assert len(mc)==122
 log("source",comp(),len(mc))
 e.Copy(sel(mc+comp()))
 des=p.SetActiveDesign(board)
 e=des.SetActiveEditor("3D Modeler")
 before=parts()
 e.SetWCS(["NAME:SetWCS Parameter","Working Coordinate System:=","Global","RegionDepCSOk:=",False])
 e.Paste()
 added=parts()-before
 log("pasted",len(added),comp(),list(added-set(mc))[:8])
 assert len(comp())==1 and len(added)==124
 inst=comp()[0]
 visible=list(e.Get3DComponentPartNames(inst))
 body=next(n for n in visible if n.startswith("Housing"))
 mod=sorted(added-set(visible))
 log("initial",bbox(body),bbox("KEEP_136"))
 move=sel(mod+[inst])
 for axis in ["X","Z"]:
  e.Rotate(move,["NAME:RotateParameters","RotateAxis:=",axis,"RotateAngle:=","90deg"])
 e.Move(move,["NAME:TranslateParameters","TranslateVectorX:=",mm(51.216306-7.4365740116),"TranslateVectorY:=",mm(9.552064-.76602738405849),"TranslateVectorZ:=",mm(1.036999958-6.62014661685758)])
 log("placed",bbox(body),bbox("KEEP_136"))
 assert max(abs(a-b) for a,b in zip(bbox(body),[40.376306,.197064,1.036999958,62.056306,15.407064,9.486999958]))<1e-5
 assert min(bbox(t)[2] for t in mod)>5.5
 group("J15_OSFP_with_MCB",mod,inst)
 bd=des.GetModule("BoundarySetup")
 log("verify",len(parts()),len(list(bd.GetExcitations())),list(bd.GetBoundaries()).count("Lumped RLC"),len(set(e.GetObjectsByMaterial("OSFP_Vendor_Cu"))&set(mod)))
 assert len(list(bd.GetExcitations()))==64
 p.SaveAs(path("DSP_J15_MCB_RF.aedt"),False)
 log("saved")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-4:])
