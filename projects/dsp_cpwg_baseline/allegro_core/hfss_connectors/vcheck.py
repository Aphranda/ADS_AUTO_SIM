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
import shutil
LOG="via_check.txt"
try:
 shutil.copyfile(path("DSP_Board_RLC.aedt"),path("ViaReview.aedt"))
 p=d.OpenProject(path("ViaReview.aedt"))
 des=p.GetActiveDesign()
 e=des.SetActiveEditor("3D Modeler")
 def at(x,y,z):
  return [n for n in e.GetBodyNamesByPosition(["NAME:Parameters","XPosition:=",x+"mm","YPosition:=",y+"mm","ZPosition:=",str(z)+"mm"]) if n not in ["Domain"] and not n.endswith("_t_fill") and not n.startswith("UNNAMED")]
 for line in open(path("signal_vias.csv")).readlines():
  net,x,y,layer=line.strip().split(",")
  z=.8575 if layer=="L2_GND" else .4605
  comps=[at(x,y,h) for h in [1.025,.98,z+.04,z]]
  vias=[v for v in comps[1] if v.startswith("via_")]
  bounds=list(e.GetObjectBoundingBox(vias[0])) if len(vias)==1 else []
  log(net,x,y,layer,comps,bounds)
 log("done")
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
