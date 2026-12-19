# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\allegro_core\hfss_connectors"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
import json,shutil,glob
LOG="portability.txt"
data=json.load(open(path("Staging/ports.json")))
dest=path('TransferCheck')
if not os.path.isdir(dest):os.mkdir(dest)
for file in sorted([os.path.basename(q)[:-5] for q in glob.glob(path('Staging/*.aedt')) if 'Master_1GHz' not in q]):
 if os.path.exists(path('pause_audit')): break
 if os.path.exists(path(LOG)) and ("'"+file+"', 'OK'") in open(path(LOG)).read():continue
 try:
  target=os.path.join(dest,file+'.aedt')
  shutil.copyfile(path("Staging/"+file+".aedt"),target)
  p=d.OpenProject(target)
  des=p.SetActiveDesign("HFSSDesign1")
  e=des.SetActiveEditor("3D Modeler")
  b=des.GetModule("BoundarySetup")
  names=set(x.split(":")[0] for x in list(b.GetExcitations())[::2])
  expected=set(data["settings"])
  if file.startswith("Pair"):
   a,c=data["pairs"][file[8:]]
   expected=set(a+c)
  st=des.GetChildObject("Analysis").GetChildObject("BCM87803")
  cfg=des.GetChildObject("Design Settings")
  flags=[cfg.GetPropValue(k) for k in ["MaterialOverride","SkipIntersection","EntityChecks"]]
  ports=len(names)
  loads=list(b.GetBoundaries()).count("Lumped RLC")
  fr=st.GetPropValue("Solution Freq")
  sweeps=list(des.GetModule("AnalysisSetup").GetSweeps("BCM87803"))
  rpt=len(list(des.GetModule("ReportSetup").GetAllReportNames()))
  log(file,ports,loads,flags,fr,sweeps,rpt,names==expected,len(list(e.GetObjectsInGroup("Solids"))))
  assert flags==[True,False,"Strict"] and loads==32+128-ports and names==expected and "26.5625" in fr and "56" in fr and "28" in fr and sweeps==["Wideband"] and rpt==(64 if ports==128 else 2)
  sw=st.GetChildObject("Wideband")
  kv=[str(sw.GetPropValue(n)) for n in ['Start','Stop','Step Size']]
  assert kv==['62.5MHz','56000MHz','62.5MHz'],kv
  assert len(list(e.GetObjectsInGroup('Solids')))==4498
  assert len(list(e.GetObjectsByMaterial("Solder Lead-Free Sn-3.5Ag-0.7Cu")))==384
  assert len(list(e.Get3DComponentDefinitionNames()))>=1
  bn=set(list(b.GetBoundaries())[::2])
  assert all(('C'+str(i)) in bn for i in range(152,184))
  assert all(('Load_'+n) in bn for n in set(data['settings'])-names)
  d.CloseProject(p.GetName())
  log(file,'OK',kv)
 except:log(traceback.format_exc());break
