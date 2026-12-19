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
LOG="final_contacts.txt"
try:
 p=d.OpenProject(path("check_copy.aedt"))
 des=p.GetActiveDesign()
 e=des.SetActiveEditor("3D Modeler")
 names=list(e.GetObjectsInGroup("Solids"))
 log(len(names),len([n for n in names if n.startswith("via_")]),list(e.GetObjectBoundingBox("terminal_VISIBLE")),list(des.GetModule("BoundarySetup").GetExcitations())[:12])
 def at(x,y,z):
  return list(e.GetBodyNamesByPosition(["NAME:Parameters","XPosition:=",str(x)+"mm","YPosition:=",str(y)+"mm","ZPosition:=",str(z)+"mm"]))
 def mm(x):return "%.9fmm"%x
 def box(n,x,y,w,h):
  e.CreateBox(["NAME:BoxParameters","XPosition:=",mm(x-w/2),"YPosition:=",mm(y-h/2),"ZPosition:=","1.002000028mm","XSize:=",mm(w),"YSize:=",mm(h),"ZSize:=","0.03499993mm"],["NAME:Attributes","Name:=",n,"MaterialValue:=",'"copper"',"SolveInside:=",False])
 box("GapRX7",53.616352,9.895586,1.15,1.45)
 e.Subtract(["NAME:Selections","Blank Parts:=","TOP_L1","Tool Parts:=","GapRX7"],["NAME:SubtractParameters","KeepOriginals:=",False])
 for x,n,land in [(53.316378,"RX7P","TOP_L127"),(53.916326,"RX7N","TOP_L113")]:
  box(n,x,9.895586,.3,1.2)
  e.Unite(["NAME:Selections","Selections:=",land+","+n],["NAME:UniteParameters","KeepOriginals:=",False])
  assert land in at(x,9.895586,1.025) and "TOP_L1" not in at(x,9.895586,1.025)
 p.SaveAs(path("DSP_HFSS_Connectors.aedt"),True)
 for line in open(path("original_pins.txt")):
  a=line.strip().replace('"','').split('|')
  if a[0]!='P' or a[1] not in ('J15','J20','J21') or not a[2].isdigit() or int(a[2])>(60 if a[1]=='J15' else 16):continue
  x,y=[float(v)*.0254 for v in a[4].strip('()').split()]
  if a[1]=="J15" and a[3].startswith("D1_"):
   for dy in [-.21,-.13,.13,.21]:
    if "TOP_L1" in at(x,y+dy,1.025) and "terminal_VISIBLE" in at(x,y+dy,1.047):log("ground_check",a[2],dy)
  log(a[1],a[2],a[3],at(x,y,1.025),at(x,y,1.047))
 log("done")
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
