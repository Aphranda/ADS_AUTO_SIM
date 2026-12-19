# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv,json,time
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=os.path.dirname(os.path.abspath(__file__))
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path('slim.log.txt'),'a') as f:f.write(repr(a)+'\n')
def setup():
 global des,e,b
 des=p.SetActiveDesign("HFSSDesign1")
 e=des.SetActiveEditor("3D Modeler")
 b=des.GetModule("BoundarySetup")
def objects(kind):return list(e.GetObjectsInGroup(kind))
def bbox(n):return list(map(float,e.GetObjectBoundingBox(n)))
try:
 log("opening",time.ctime())
 p=d.OpenProject(path("RX1_Slim.aedt"))
 setup()
 log("open",time.ctime(),e.GetModelUnits(),list(b.GetExcitations()))
 solids=objects("Solids")
 sheets=objects("Sheets")
 row={}
 for n in solids:
  row[n]=bbox(n)
 with open(path('inventory.json'),'w') as f:json.dump([row,sheets,list(b.GetBoundaries())],f)
 log("inventory",len(row),len(sheets),time.ctime())
 for i in range(240):
  if os.path.exists(path("execute.ready")):break
  time.sleep(5)
 if os.path.exists(path("execute.ready")):
  execfile(path("trim_model.py"))
 else:log("no edit")
 d.CloseProject(p.GetName())
 log("closed")
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
