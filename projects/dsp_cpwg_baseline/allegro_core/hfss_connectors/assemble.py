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
LOG="assemble.txt"
try:
 p=d.OpenProject(path("PCB3D.aedt"))
 des=p.GetActiveDesign()
 e=des.SetActiveEditor("3D Modeler")
 e.SetModelUnits(["NAME:Units Parameter","Units:=","mm","Rescale:=",False])
 def bbox(n):return list(e.GetObjectBoundingBox(n))
 def solids():return set(e.GetObjectsInGroup("Solids"))
 b=des.GetModule("BoundarySetup")
 log(bbox("BOTTOM"),list(b.GetBoundaries())[:10],[n for n in solids() if 'airbox' in n.lower()])
 assert abs(float(bbox("BOTTOM")[0])-4.312666)<.001
 if "airbox_RAD" in b.GetBoundaries():b.DeleteBoundaries(["airbox_RAD"])
 if "airbox" in solids():e.Delete(["NAME:Selections","Selections:=","airbox"])
 e.CreateBox(["NAME:BoxParameters","XPosition:=","-12mm","YPosition:=","-15mm","ZPosition:=","-12mm","XSize:=","128mm","YSize:=","120mm","ZSize:=","36mm"],["NAME:Attributes","Name:=","Domain","Flags:=","Wireframe#","Transparency:=",.95,"MaterialValue:=",'"vacuum"',"SolveInside:=",True])
 b.AssignRadiation(["NAME:OpenRegion","Objects:=",["Domain"]])
 e.CreateRelativeCS(["NAME:RelativeCSParameters","Mode:=","Axis/Position","OriginX:=","51.216306mm","OriginY:=","9.552064mm","OriginZ:=","8.626999958mm","XAxisXvec:=","0mm","XAxisYvec:=","1mm","XAxisZvec:=","0mm","YAxisXvec:=","0mm","YAxisYvec:=","0mm","YAxisZvec:=","1mm"],["NAME:Attributes","Name:=","J15_OSFP"])
 e.SetWCS(["NAME:SetWCS Parameter","Working Coordinate System:=","Global","RegionDepCSOk:=",False])
 name=osfp(e,"J15_OSFP")
 for n in e.Get3DComponentPartNames(name):log(n,bbox(n))
 p.GetDefinitionManager().AddMaterial(["NAME:TH_PEEK","CoordinateSystemType:=","Cartesian","BulkOrSurfaceType:=",1,["NAME:PhysicsTypes","set:=",["Electromagnetic"]],"permittivity:=","3.2","dielectric_loss_tangent:=","0.0013"])
 for ref in ["J20","J21"]:
  for kind,mat in zip(["Brass","PEEK","Sleeve","Pin"],["brass","TH_PEEK","copper","copper"]):
   before=solids()
   step(e,ref+"_"+kind+".step")
   ns=sorted(solids()-before)
   log(ref,kind,len(ns),ns[0],bbox(ns[0]))
   assert len(ns)==(1 if kind=="Brass" else 16)
   e.AssignMaterial(["NAME:Selections","Selections:=",",".join(ns)],["NAME:Attributes","MaterialValue:=",'"'+mat+'"',"SolveInside:=",mat=="TH_PEEK"])
   log(e.GetPropertyValue("Geometry3DAttributeTab",ns[0],"Material"))
 e.FitAll()
 p.SaveAs(path("DSP_Assembly.aedt"),True)
 log("saved",len(solids()),list(b.GetBoundaries())[:10])
 log("validation",des.ValidateDesign(path("validation.txt")))
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
