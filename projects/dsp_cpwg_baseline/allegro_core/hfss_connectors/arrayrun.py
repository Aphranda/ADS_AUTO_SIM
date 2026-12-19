# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\allegro_core\hfss_connectors"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
LOG="arrayrun.txt"
try:
 p=d.OpenProject(path("J20_28GHz.aedt"))
 des=p.SetActiveDesign("J20_16CH")
 p.SaveAs(path("J20_Array28.aedt"),False)
 log("start",len(list(des.GetModule("BoundarySetup").GetExcitations()))//2)
 des.Analyze("At28GHz")
 log("returned",list(d.GetMessages("","",1))[-5:])
 p.Save()
 des.GetModule("Solutions").ExportNetworkData("",["At28GHz : LastAdaptive"],3,path("J20_Array28.s32p"),["All"],True,50,"S",-1,0,15,True,True,False)
 log("exported")
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
