# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv,time
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=os.path.dirname(os.path.abspath(__file__))
def log(*a):
 with open(os.path.join(root,'progress.txt'),'a') as f:f.write(repr(a)+'\n')
def img(tag,view,sel=""):
 try:
  e.FitAll()
  e.ExportModelImageToFile(os.path.join(root,tag+".png"),2600,2200,["NAME:SaveImageParams","ShowAxis:=","False","ShowGrid:=","False","ShowRuler:=","False","ShowRegion:=","False","Selections:=",sel,"FieldPlotSelections:=","none","Orientation:=",view])
  log("saved",tag)
 except:log(traceback.format_exc())
for name in ["FullView","SlimView","RFView"]:
 try:
  log("opening",name,time.ctime())
  p=d.OpenProject(os.path.join(root,name+".aedt"))
  des=p.SetActiveDesign("J20_16CH" if name=="RFView" else "HFSSDesign1")
  e=des.SetActiveEditor("3D Modeler")
  def parts():return list(e.GetObjectsInGroup("Solids"))
  def drop(ns):
   if ns:e.Delete(["NAME:Selections","Selections:=",",".join(ns)])
  log('opened',name,len(parts()))
  img(name+"_top","top")
  img(name+"_iso","isometric")
  img(name+"_tri","trimetric")
  if name=="RFView":
   img("RF_top","top")
   des=p.SetActiveDesign("J20_CH01")
   e=des.SetActiveEditor("3D Modeler")
   img("RF_single","isometric")
  else:
   drop([n for n in parts() if n in ["Domain","TOP_L1","BOTTOM","L3_GND","L2_GND","L4_ART"] or n.startswith("UNNAMED") or n.endswith("_t_fill")])
   img(name+"_cut","isometric")
   img(name+"_plan","top")
   drop([n for n in parts() if n.startswith("via_")])
   img(name+"_path","isometric")
   img(name+"_plain","top")
   if name=="SlimView":
    drop([n for n in parts() if not n.startswith("KEEP_") and not n.endswith("_VISIBLE")])
    drop(list(e.GetObjectsInGroup("Sheets")))
    img("OSFP_close","isometric")
    img("OSFP_side","right")
  d.CloseProject(p.GetName())
 except:log(traceback.format_exc())
log("finished")
