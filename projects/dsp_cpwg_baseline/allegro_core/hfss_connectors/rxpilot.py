# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\allegro_core\hfss_connectors"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
LOG="rxpilot.txt"
try:
 p=d.OpenProject(path("RX1_1GHz.aedt"))
 des=p.SetActiveDesign("HFSSDesign1")
 b=des.GetModule("BoundarySetup")
 am=des.GetModule("AnalysisSetup")
 cfg=des.GetChildObject("Design Settings")
 log(len(list(b.GetExcitations()))//2,cfg.GetPropValue("MaterialOverride"),cfg.GetPropValue("SkipIntersection"))
 assert len(list(b.GetExcitations()))==8 and cfg.GetPropValue("MaterialOverride") and not cfg.GetPropValue("SkipIntersection")
 log("ports",list(b.GetExcitations()),list(b.GetBoundaries()).count("Lumped RLC"))
 assert list(b.GetBoundaries()).count("Lumped RLC")==156
 assert set(n.split(":")[0] for n in list(b.GetExcitations())[::2])==set(["DSPPORT_D2","DSPPORT_D1","MCB_TX1N","MCB_TX1P"])
 rm=des.GetModule("ReportSetup")
 rm.DeleteReports(list(rm.GetAllReportNames()))
 am.DeleteSetups(["BCM87803"])
 am.InsertSetup("HfssDriven",["NAME:Test1GHz","Frequency:=","1GHz","MaxDeltaS:=",0.035,"MaximumPasses:=",3,"MinimumPasses:=",2,"MinimumConvergedPasses:=",1,"PercentRefinement:=",12,"IsEnabled:=",True,"BasisOrder:=",0,"UseIterativeSolver:=",True,"SaveRadFieldsOnly:=",False,"SaveAnyFields:=",False])
 p.Save()
 des.GetModule("MeshSetup").InitialMeshSettings(["NAME:MeshSettings",["NAME:GlobalSurfApproximation","CurvedSurfaceApproxChoice:=","ManualSettings","SurfDevChoice:=",0,"NormalDevChoice:=",2,"NormalDev:=","30deg","AspectRatioChoice:=",1],["NAME:GlobalCurvilinear","Apply:=",False],["NAME:GlobalModelRes","UseAutoLength:=",True],"MeshMethod:=","AnsoftTAU","UseAlternativeMeshMethodsAsFallBack:=",True])
 p.Save()
 log("saved and starting")
 des.Analyze("Test1GHz")
 log("analysis returned",list(d.GetMessages("","",2))[-5:])
 p.Save()
 des.GetModule("Solutions").ExportNetworkData("",["Test1GHz : LastAdaptive"],3,path("RX1_1GHz.s4p"),["All"],True,50,"S",-1,0,15,True,True,False)
 log("exported")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
