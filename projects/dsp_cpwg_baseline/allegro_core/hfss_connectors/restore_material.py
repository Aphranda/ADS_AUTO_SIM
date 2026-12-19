# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\allegro_core\hfss_connectors"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
LOG="cu_restore.txt"
def snapshot(des):
 b=des.GetModule("BoundarySetup")
 e=des.SetActiveEditor("3D Modeler")
 s=des.GetModule("AnalysisSetup")
 setups=list(s.GetSetups())
 sw=[]
 for n in setups:
  try:sw.append([n,list(s.GetSweeps(n))])
  except:sw.append([n,"unavailable"])
 data=[des.GetName(),des.GetSolutionType(),list(b.GetExcitations()),list(b.GetBoundaries()),setups,sw,len(list(e.GetObjectsInGroup("Solids"))),len(list(e.GetObjectsInGroup("Sheets")))]
 log("design",data)
 return data
def copper(e,name):
 return [n for n in e.GetObjectsInGroup("Solids") if e.GetPropertyValue("Geometry3DAttributeTab",n,"Material").strip('"').lower()==name.lower()]
try:
 p=d.OpenProject(path("DSP_Board_RLC_OSFP.aedt"))
 des=p.SetActiveDesign("sim_solve")
 e=des.SetActiveEditor("3D Modeler")
 old=copper(e,"copper")
 log("copper",len(old),old[:6])
 assert old
 dm=p.GetDefinitionManager()
 dm.AddMaterial(["NAME:OSFP_Vendor_Cu","CoordinateSystemType:=","Cartesian","BulkOrSurfaceType:=",1,["NAME:PhysicsTypes","set:=",["Electromagnetic","Thermal","Structural"]],"permeability:=","0.999991","conductivity:=","58000000","thermal_conductivity:=","400","mass_density:=","8933","specific_heat:=","385","youngs_modulus:=","120000000000","poissons_ratio:=","0.38","thermal_expansion_coefficient:=","1.77e-05"])
 e.ChangeProperty(["NAME:AllTabs",["NAME:Geometry3DAttributeTab",["NAME:PropServers"]+old,["NAME:ChangedProps",["NAME:Material","Value:=",'"OSFP_Vendor_Cu"']]]])
 log("changed",len(copper(e,"OSFP_Vendor_Cu")))
 assert sorted(copper(e,"OSFP_Vendor_Cu"))==sorted(old)
 p.SetActiveDesign("HFSSDesign1")
 out="DSP_OSFP_Integrated.aedt"
 p.SaveAs(path(out),False)
 log("saved")
 d.CloseProject(p.GetName())
 p=d.OpenProject(path(out))
 v=p.SetActiveDesign("sim_solve")
 snapshot(v)
 e=v.SetActiveEditor("3D Modeler")
 log("rechecked",sorted(copper(e,"OSFP_Vendor_Cu"))==sorted(old),len(copper(e,"copper")))
 snapshot(p.SetActiveDesign("HFSSDesign1"))
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
