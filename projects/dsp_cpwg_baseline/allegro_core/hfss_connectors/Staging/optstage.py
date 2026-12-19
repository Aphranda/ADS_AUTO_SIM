# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=os.path.dirname(os.path.abspath(__file__))
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
import json,time,shutil
LOG="optstage.txt"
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
def assignment(n):
 return settings[n]
def remove(names):
 b.DeleteBoundaries(names)
def terminate(n):
 a,c=assignment(n)
 b.AssignLumpedRLC(["NAME:Load_"+n,"Objects:=",[n],["NAME:CurrentLine","Start:=",map(mm,a),"End:=",map(mm,c)],"RLC Type:=","Series","UseResist:=",True,"Resistance:=","50ohm","UseInduct:=",False,"UseCap:=",False])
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
def assign(n,a,bb):
 b.AssignLumpedPort(["NAME:"+n,"Objects:=",[n],"DoDeembed:=",False,"RenormalizeAllTerminals:=",True,["NAME:Modes",["NAME:Mode1","ModeNum:=",1,"UseIntLine:=",True,["NAME:IntLine","Start:=",map(mm,a),"End:=",map(mm,bb)],"AlignmentGroup:=",0,"CharImp:=","Zpi","RenormImp:=","50ohm"]],"ShowReporterFilter:=",False,"ReporterFilter:=",[True],"Impedance:=","50ohm"])
def active():
 return set(s.split(":")[0] for s in list(b.GetExcitations())[::2])
def change(nextports):
 prev=active()
 expired=sorted(prev-nextports)
 added=sorted(nextports-prev)
 if added:remove(["Load_"+n for n in added])
 for n in added:assign(n,*settings[n])
 if expired:remove(expired)
 for n in expired:terminate(n)
 assert active()==nextports
def save(name,count):
 assert len(active())==count
 assert list(b.GetBoundaries()).count("Lumped RLC")==32+128-count
 audit(des)
 log("writing",name,count,len(list(rm.GetAllReportNames())))
 p.SaveAs(path(name+".aedt"),False)
 audit(des)
 log("saved",name,time.asctime())
def clear():
 reports=list(rm.GetAllReportNames())
 if reports:rm.DeleteReports(reports)
def add_pair(k):
 u,v=pairs[k]
 report(des,"Sdd_"+k,[sdd(v,u),sdd(u,u),sdd(v,v),sdd(u,v)])
 report(des,"Scd_"+k,[sdc(v,u),sdc(u,v)])
def xtalk(tag):
 for drive in [0,1]:
  end=drive if tag=="NEXT" else 1-drive
  for name in names:
   victims=[sdd(pairs[k][end],pairs[name][drive]) for k in names if k!=name]
   report(des,tag+("_FromDSP_" if drive==0 else "_FromConn_")+name,victims)
try:
 data=json.load(open(path("ports.json")))
 assert not data["verified"]
 pairs=data["pairs"]
 names=sorted(pairs)
 settings=data["settings"]
 assert len(names)==32 and len(settings)==128
 src=path("Master_1GHz.aedt")
 p=d.OpenProject(src)
 des=p.SetActiveDesign("HFSSDesign1")
 b=des.GetModule("BoundarySetup")
 rm=des.GetModule("ReportSetup")
 assert active()==set(settings)
 setup(des)
 clear()
 for k in names:add_pair(k)
 save("All128",128)
 for tag in ["NEXT","FEXT"]:
  clear()
  xtalk(tag)
  save(tag,128)
 clear()
 for i,k in enumerate(names):
  if i>=16:continue
  change(set(pairs[k][0]+pairs[k][1]))
  add_pair(k)
  save("Pair_%02d_%s"%(i+1,k),4)
  clear()
 d.CloseProject(p.GetName())
 log("finished")
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-4:])
