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
LOG="rf_run.txt"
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
def build(full):
 global e,b,des
 dn="J20_16CH" if full else "J20_CH01"
 p.InsertDesign("HFSS",dn,"DrivenModal","")
 des=p.SetActiveDesign(dn)
 e=des.SetActiveEditor("3D Modeler")
 b=des.GetModule("BoundarySetup")
 e.SetModelUnits(["NAME:Units Parameter","Units:=","mm","Rescale:=",False])
 for f,mat in [("J20_Brass","J20_Brass"),("J20_PEEK","J20_PEEK"),("J20_Sleeve","J20_BeCu"),("RF_Inner","J20_BeCu")]:
  old=solids()
  step(e,("" if full else "CH1_")+f+".step")
  ns=sorted(solids()-old)
  assert len(ns)==(16 if full and f!="J20_Brass" else 1)
  e.AssignMaterial(sel(",".join(ns)),["NAME:Attributes","MaterialValue:=",'"'+mat+'"',"SolveInside:=",mat=="J20_PEEK"])
 box=map(float,e.GetModelBoundingBox())
 x,y,z=[a-3 for a in box[:3]]
 w,h,l=[a-c+6 for a,c in zip(box[3:],box[:3])]
 e.CreateBox(["NAME:BoxParameters","XPosition:=",mm(x),"YPosition:=",mm(y),"ZPosition:=",mm(z),"XSize:=",mm(w),"YSize:=",mm(h),"ZSize:=",mm(l)],["NAME:Attributes","Name:=","Domain","Flags:=","Wireframe#","Transparency:=",1.0,"MaterialValue:=",'"vacuum"',"SolveInside:=",True])
 b.AssignRadiation(["NAME:Open","Objects:=",["Domain"]])
 z0=1.036999958 if full else 0
 for i,x,y in (json.load(open(path("rfxy.json"))) if full else [(1,0,0)]):
  port("PCB_%02d"%i,x,y,z0+.4,.35,.925)
  port("RF_%02d"%i,x,y,z0+4.4,.18,.84)
 log(dn,list(b.GetExcitations()))
 des.GetModule("AnalysisSetup").InsertSetup("HfssDriven",["NAME:At28GHz","Frequency:=","28GHz","MaxDeltaS:=",0.02,"MaximumPasses:=",8,"MinimumPasses:=",2,"MinimumConvergedPasses:=",2,"PercentRefinement:=",25,"IsEnabled:=",True,"BasisOrder:=",1,"SaveRadFieldsOnly:=",False,"SaveAnyFields:=",False])
 e.FitAll()
def export():
 des.GetModule("Solutions").ExportNetworkData("",["At28GHz : LastAdaptive"],3,path("J20_28GHz.s2p"),["All"],True,50,"S",-1,0,15,True,True,False)
try:
 p=d.NewProject()
 dm=p.GetDefinitionManager()
 for mat,props in [("J20_Brass",["conductivity:=","15000000"]),("J20_BeCu",["conductivity:=","12760000"]),("J20_PEEK",["permittivity:=","3.2","dielectric_loss_tangent:=","0.0013"])]:
  dm.AddMaterial(["NAME:"+mat,"CoordinateSystemType:=","Cartesian","BulkOrSurfaceType:=",1,["NAME:PhysicsTypes","set:=",["Electromagnetic"]]]+props)
 build(False)
 p.SaveAs(path("J20_28GHz.aedt"),True)
 valid=des.ValidateDesign(path("single_validation.txt"))
 log("validation",valid)
 if valid:
  des.Analyze("At28GHz")
  log("solved",list(d.GetMessages("","",1))[-8:])
  p.Save()
  try:export()
  except:log(traceback.format_exc())
 build(True)
 p.Save()
 log("full_check",des.ValidateDesign(path("array_validation.txt")))
 p.SetActiveDesign("J20_CH01")
 p.Save()
 d.CloseProject(p.GetName())
except: log(traceback.format_exc(),list(d.GetMessages("","",2))[-6:])
