# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=os.path.dirname(os.path.abspath(__file__))
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
import json,time,shutil
LOG="wideband_readback.txt"
def mm(x):return "%.12fmm"%x
def setup(des):
 des.SetDesignSettings(["NAME:Design Settings Data","Allow Material Override:=",True,"Perform Minimal validation:=",False,"Port Validation Settings:=","Standard"],["NAME:Model Validation Settings","EntityCheckLevel:=","Strict","IgnoreUnclassifiedObjects:=",False,"SkipIntersectionChecks:=",False])
 am=des.GetModule("AnalysisSetup")
 for name in list(am.GetSetups()):am.DeleteSetups([name])
 am.InsertSetup("HfssDriven",["NAME:BCM87803","SolveType:=","MultiFrequency",["NAME:MultipleAdaptiveFreqsSetup","26.5625GHz:=",[.015],"28GHz:=",[.015],"56GHz:=",[.015]],"Frequency:=","56GHz","MaxDeltaS:=",.015,"MaximumPasses:=",12,"MinimumPasses:=",3,"MinimumConvergedPasses:=",2,"PercentRefinement:=",20,"IsEnabled:=",True,"BasisOrder:=",1,"SaveRadFieldsOnly:=",False,"SaveAnyFields:=",False])
 am.InsertFrequencySweep("BCM87803",["NAME:Wideband","IsEnabled:=",True,"RangeType:=","LinearStep","RangeStart:=","62.5MHz","RangeEnd:=","56GHz","RangeStep:=","62.5MHz","Type:=","Interpolating","InterpTolerance:=",0.25,"InterpMaxSolns:=",301,"InterpMinSolns:=",5,"InterpMinSubranges:=",3,"SaveFields:=",False,"SaveRadFields:=",False,"ExtrapToDC:=",False,"EnforcePassivity:=",True])
 log("setup",list(am.GetSetups()),list(am.GetSweeps("BCM87803")))
def report(des,n,ys):
 des.GetModule("ReportSetup").CreateReport(n,"Modal Solution Data","Rectangular Plot","BCM87803 : Wideband",["Domain:=","Sweep"],["Freq:=",["All"]],["X Component:=","Freq","Y Component:=",ys],[])
def sdd(o,i):
 return "dB((S(%s:1,%s:1)-S(%s:1,%s:1)-S(%s:1,%s:1)+S(%s:1,%s:1))/2)"%(o[0],i[0],o[0],i[1],o[1],i[0],o[1],i[1])
def sdc(o,i):
 return "dB((S(%s:1,%s:1)-S(%s:1,%s:1)+S(%s:1,%s:1)-S(%s:1,%s:1))/2)"%(o[0],i[0],o[0],i[1],o[1],i[0],o[1],i[1])
def audit(des):
 cfg=des.GetChildObject("Design Settings")
 flags={k:cfg.GetPropValue(k) for k in ["MaterialOverride","SkipIntersection","IgnoreUnclassified","EntityChecks","DesignValidations"]}
 st=des.GetChildObject("Analysis").GetChildObject("BCM87803")
 fr=st.GetPropValue("Solution Freq")
 log("flags",flags,fr)
 assert flags["MaterialOverride"] and not flags["SkipIntersection"]
 assert "26.5625" in fr and "56" in fr and "28" in fr
def bind():
 global p,des,e,b,rm
 p=d.OpenProject(path("RX1_Slim_56GHz.aedt"))
 des=p.SetActiveDesign("HFSSDesign1")
 e=des.SetActiveEditor("3D Modeler")
 b=des.GetModule("BoundarySetup")
 rm=des.GetModule("ReportSetup")
def verify():
 audit(des)
 st=des.GetChildObject("Analysis").GetChildObject("BCM87803")
 am=des.GetModule("AnalysisSetup")
 assert list(am.GetSetups())==["BCM87803"] and list(am.GetSweeps("BCM87803"))==["Wideband"]
 sw=st.GetChildObject("Wideband")
 kv=[str(sw.GetPropValue(n)) for n in ["Start","Stop","Step Size"]]
 names=list(b.GetExcitations())
 solids=list(e.GetObjectsInGroup("Solids"))
 balls=list(e.GetObjectsByMaterial("Solder Lead-Free Sn-3.5Ag-0.7Cu"))
 vias=[s for s in solids if s.startswith("via_")]
 reports=list(rm.GetAllReportNames())
 log("inventory",len(solids),len(balls),len(vias),names,list(b.GetBoundaries()),list(e.Get3DComponentDefinitionNames()))
 log("sweep",kv,"reports",reports)
 assert (len(solids),len(balls),len(vias))==(625,51,378)
 assert len(names)==8 and set(n.split(":")[0] for n in names[::2])==set(u+v)
 assert len(list(e.Get3DComponentDefinitionNames()))==1 and not list(b.GetBoundaries()).count("Lumped RLC")
 assert kv==["62.5MHz","56000MHz","62.5MHz"]
 assert set(reports)==set(["Sdd_J15_D1_RX1_OUT","Scd_J15_D1_RX1_OUT"])
 assert des.GetChildObject("Design Settings").GetPropValue("EntityChecks")=="Strict"
try:
 log("begin",time.asctime())
 u=["DSPPORT_D2","DSPPORT_D1"]
 v=["MCB_TX1N","MCB_TX1P"]
 bind()
 log("opened",time.asctime())
 assert list(des.GetModule("AnalysisSetup").GetSetups())==["Test1GHz"]
 setup(des)
 report(des,"Sdd_J15_D1_RX1_OUT",[sdd(v,u),sdd(u,u),sdd(v,v),sdd(u,v)])
 report(des,"Scd_J15_D1_RX1_OUT",[sdc(v,u),sdc(u,v)])
 p.Save()
 log("saved",time.asctime())
 verify()
 d.CloseProject(p.GetName())
 bind()
 verify()
 d.CloseProject(p.GetName())
 log("REOPEN OK",time.asctime())
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-4:])
