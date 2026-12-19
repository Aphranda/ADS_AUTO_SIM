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
LOG="finish.txt"
D=json.load(open(path("features.json")))
try:
 p=d.OpenProject(path("DSP_Board_AC.aedt"))
 des=p.GetActiveDesign()
 e=des.SetActiveEditor("3D Modeler")
 bd=des.GetModule("BoundarySetup")
 def solids():return set(e.GetObjectsInGroup("Solids"))
 old=solids()
 step(e,"GroundPads.step")
 new=sorted(solids()-old)
 log("pads",len(new))
 assert len(new)==108
 e.AssignMaterial(["NAME:Selections","Selections:=",",".join(new)],["NAME:Attributes","MaterialValue:=",'"copper"',"SolveInside:=",False])
 e.Unite(["NAME:Selections","Selections:=","TOP_L1,"+",".join(new)],["NAME:UniteParameters","KeepOriginals:=",False])
 log("ground",len(solids()),len(list(e.GetObjectsInGroup("Sheets"))))
 p.SaveAs(path("DSP_Board_RLC.aedt"),True)
 log("saved",list(bd.GetBoundaries()),len([n for n in solids() if n.startswith("via_")]))
 def at(x,y,z):return [n for n in e.GetBodyNamesByPosition(["NAME:Parameters","XPosition:=",str(x)+"mm","YPosition:=",str(y)+"mm","ZPosition:=",str(z)+"mm"]) if n not in ["TOP_t_fill","Domain"]]
 for ref,pn,x,y,cu,pin in D["th"]:
  for dx in [-.04,.04]:
   if cu not in at(x+dx,y,1.025) or pin not in at(x+dx,y,1.042):log("tip_error",ref,pn,dx)
 for pn,x,y,cu in D["u"]+D["g"]:
  if at(x,y,1.025)!=[cu]:log("ball_error",pn,at(x,y,1.025))
 for ref,x,y,X,Y,u,v,ca,cb in D["c"]:
  if at(x,y,1.025)!=[ca] or at(X,Y,1.025)!=[cb] or at((x+X)/2,(y+Y)/2,1.025):log("cap_error",ref)
 log("samples_done")
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
