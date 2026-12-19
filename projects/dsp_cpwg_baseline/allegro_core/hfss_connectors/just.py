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
LOG="just.txt"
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
try:
 p=d.OpenProject(path("DSP_OSFP_Integrated.aedt"))
 dest="Connectors_J15_J20_J21"
 p.InsertDesign("HFSS",dest,"DrivenTerminal","")
 des=p.SetActiveDesign(dest)
 e=des.SetActiveEditor("3D Modeler")
 e.SetModelUnits(["NAME:Units Parameter","Units:=","mm","Rescale:=",False])
 e.CreateRelativeCS(["NAME:RelativeCSParameters","Mode:=","Axis/Position","OriginX:=","51.216306mm","OriginY:=","9.552064mm","OriginZ:=","8.626999958mm","XAxisXvec:=","0mm","XAxisYvec:=","1mm","XAxisZvec:=","0mm","YAxisXvec:=","0mm","YAxisYvec:=","0mm","YAxisZvec:=","1mm"],["NAME:Attributes","Name:=","J15_OSFP"])
 e.SetWCS(["NAME:SetWCS Parameter","Working Coordinate System:=","Global","RegionDepCSOk:=",False])
 inst=osfp(e,"J15_OSFP")
 group("J15_OSFP_Optical",[],inst)
 log("J15",list(e.Get3DComponentPartNames(inst)))
 for ref,ang,cx,cy in [("J20",45,1171.1*.0254,2489.94*.0254),("J21",-45,2883.15*.0254,2489.99*.0254)]:
  f=ref+"_TH50J16.step"
  shutil.copyfile(path("TH_3D.step"),path(f))
  prev=solids()
  step(e,f)
  ns=sorted(solids()-prev)
  log(ref,len(ns),ns[:2])
  assert len(ns)==195
  bb={n:map(float,e.GetObjectBoundingBox(n)) for n in ns}
  body=[n for n,a in bb.items() if a[3]-a[0]>30]
  dielectric=[n for n,a in bb.items() if 1.55<a[3]-a[0]<1.6 or 1.87<a[3]-a[0]<1.9]
  pins=[n for n,a in bb.items() if abs(a[1]+3.59799547)<.0001]
  log("classes",body,len(dielectric),len(pins))
  assert len(body)==1 and len(pins)==16
  for axis,degrees in [("X",90),("Z",ang)]:
   e.Rotate(selection(ns),["NAME:RotateParameters","RotateAxis:=",axis,"RotateAngle:=",str(degrees)+"deg"])
  u=math.cos(math.radians(ang));v=math.sin(math.radians(ang))
  dx=cx-.9635530231867*u-34.9*v
  dy=cy-.9635530231867*v+34.9*u
  e.Move(selection(ns),["NAME:TranslateParameters","TranslateVectorX:=",mm(dx),"TranslateVectorY:=",mm(dy),"TranslateVectorZ:=",mm(1.036999958+3.14799547153661)])
  group(ref+"_RF_TH50J16",ns)
  log(ref,body[0],list(e.GetObjectBoundingBox(body[0])))
  for n in pins:log("tip",ref,list(e.GetObjectBoundingBox(n)))
 e.FitAll()
 log("designs",list(p.GetTopDesignList()),len(solids()))
 p.SaveAs(path("DSP_Three_Connectors.aedt"),False)
 log("saved")
 img("Three_Connectors")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-4:])
