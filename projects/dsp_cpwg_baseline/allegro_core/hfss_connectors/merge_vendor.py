# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\allegro_core\hfss_connectors"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
LOG="merge_report.txt"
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
try:
 out="DSP_Board_RLC_OSFP.aedt"
 assert not os.path.exists(path(out))
 src=d.OpenProject(path("vendor_osfp.aedt"))
 vendor=snapshot(src.SetActiveDesign("sim_solve"))
 dst=d.OpenProject(path("DSP_Board_RLC.aedt"))
 board=snapshot(dst.SetActiveDesign("HFSSDesign1"))
 d.SetActiveProject(src.GetName())
 src.CopyDesign("sim_solve")
 d.SetActiveProject(dst.GetName())
 dst.Paste()
 log("pasted",list(dst.GetTopDesignList()))
 dst.SetActiveDesign("HFSSDesign1")
 dst.SaveAs(path(out),False)
 log("saved")
 d.CloseProject(dst.GetName())
 d.CloseProject(src.GetName())
 p=d.OpenProject(path(out))
 log("reopened",list(p.GetTopDesignList()))
 v=snapshot(p.SetActiveDesign("sim_solve"))
 u=snapshot(p.SetActiveDesign("HFSSDesign1"))
 log("matches",v==vendor,u==board,"wave",v[2].count("Wave Port"),"rlc",u[3].count("Lumped RLC"))
 d.CloseProject(p.GetName())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
