# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=u"__RUN_DIR__"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
LOG="status.txt"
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
 assert list(am.GetSetups())==["Test1GHz"]
 log("starting Test1GHz")
 des.Analyze("Test1GHz")
 log("analysis returned",list(d.GetMessages("","",2))[-5:])
 p.Save()
 des.GetModule("Solutions").ExportNetworkData("",["Test1GHz : LastAdaptive"],3,path("RX1_1GHz.s4p"),["All"],True,50,"S",-1,0,15,True,True,False)
 assert os.path.getsize(path("RX1_1GHz.s4p"))>100
 log("exported")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
