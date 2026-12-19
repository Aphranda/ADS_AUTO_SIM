# -*- coding: utf-8 -*-
import os,traceback,ScriptEnv
ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
d=oDesktop
root=r"D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\allegro_core\hfss_connectors"
def path(f):return os.path.join(root,f)
def log(*a):
 with open(path(LOG),"a") as f:f.write(repr(a)+"\n")
def osfp(e,cs="Global"):
 return e.Insert3DComponent(["NAME:InsertComponentData","TargetCS:=",cs,"ComponentFile:=",path("OSFP.a3dcomp"),"IsLocal:=",False,"UniqueIdentifier:=","",["NAME:InstanceParameters","GeometryParameters:=","","MaterialParameters:=","","DesignParameters:=",""],"Password:=",""])
def step(e,file):
 e.Import(["NAME:NativeBodyParameters","HealOption:=",0,"Options:=","-1","FileType:=","UnRecognized","MaxStitchTol:=",-1,"ImportFreeSurfaces:=",False,"GroupByAssembly:=",False,"CreateGroup:=",False,"MergeFacesAngle:=",-1,"PointCoincidenceTol:=",1e-6,"CreateLightweightPart:=",False,"ImportMaterialNames:=",False,"SeparateDisjointLumps:=",True,"SourceFile:=",path(file),"STLFileUnit:=","Auto"])
import json,math
LOG="build.txt"
D=json.load(open(path("features.json")))
def mm(v):return "%.12fmm"%v
z=1.002000028
top=1.036999958
def attr(n):return ["NAME:Attributes","Name:=",n,"MaterialValue:=",'"copper"',"SolveInside:=",False]
def sel(s):return ["NAME:Selections","Selections:=",s]
def cyl(n,x,y,r,Z=z,h=top-z):
 e.CreateCylinder(["NAME:CylinderParameters","XCenter:=",mm(x),"YCenter:=",mm(y),"ZCenter:=",mm(Z),"Radius:=",mm(r),"Height:=",mm(h),"WhichAxis:=","Z","NumSides:=","0"],attr(n))
def unite(a,n):
 e.Unite(sel(a+","+n),["NAME:UniteParameters","KeepOriginals:=",False])
def rect(n,x,y,u,v,w,h):
 e.CreateBox(["NAME:BoxParameters","XPosition:=",mm(x*u+y*v-w/2),"YPosition:=",mm(-x*v+y*u-h/2),"ZPosition:=",mm(z),"XSize:=",mm(w),"YSize:=",mm(h),"ZSize:=",mm(top-z)],attr(n))
 rot(n,u,v)
def rot(n,u,v):
 e.Rotate(sel(n),["NAME:RotateParameters","RotateAxis:=","Z","RotateAngle:=",str(round(math.degrees(math.atan2(v,u))))+"deg"])
def rlc(ref,x,y,X,Y,u,v):
 a=x+.149987*u;b=y+.149987*v;c=X-.149987*u;f=Y-.149987*v
 n="AC_"+ref
 e.CreateRectangle(["NAME:RectangleParameters","IsCovered:=",True,"XStart:=",mm(a*u+b*v),"YStart:=",mm(-a*v+b*u-.1),"ZStart:=",mm(top),"Width:=",mm((c-a)*u+(f-b)*v),"Height:=","0.2mm","WhichAxis:=","Z"],["NAME:Attributes","Name:=",n])
 rot(n,u,v)
 bd.AssignLumpedRLC(["NAME:"+ref,"Objects:=",[n],["NAME:CurrentLine","Start:=",[mm(a),mm(b),mm(top)],"End:=",[mm(c),mm(f),mm(top)]],"RLC Type:=","Series","UseResist:=",False,"UseInduct:=",False,"UseCap:=",True,"Capacitance:=","100nF"])
try:
 p=d.OpenProject(path("DSP_HFSS_Connectors.aedt"))
 des=p.GetActiveDesign()
 e=des.SetActiveEditor("3D Modeler")
 bd=des.GetModule("BoundarySetup")
 cuts=[]
 for pn,x,y,cu in D["u"]:
  n="Clear_"+pn
  cyl(n,x,y,.225)
  cuts.append(n)
 for ref,x,y,X,Y,u,v,ca,cb in D["c"]:
  n="Clear_"+ref
  rect(n,(x+X)/2,(y+Y)/2,u,v,.99,.49)
  cuts.append(n)
 log("cutting",len(cuts))
 e.Subtract(["NAME:Selections","Blank Parts:=","TOP_L1","Tool Parts:=",",".join(cuts)],["NAME:SubtractParameters","KeepOriginals:=",False])
 log("cleared")
 for pn,x,y,cu in D["u"]:
  n="U5_"+pn
  cyl(n,x,y,.16002)
  unite(cu,n)
 log("u5")
 for ref,x,y,X,Y,u,v,ca,cb in D["c"]:
  for i,(xx,yy,cu) in enumerate([(x,y,ca),(X,Y,cb)]):
   n=ref+"_pad"+str(i+1)
   rect(n,xx,yy,u,v,.299974,.329946)
   unite(cu,n)
  rlc(ref,x,y,X,Y,u,v)
 log("rlc",list(bd.GetBoundaries()))
 for ref,pn,x,y,cu,pin in D["th"]:
  n=ref+"_contact"+pn
  cyl(n,x,y,.05,top,.03)
  unite(pin,n)
 log("TH")
 p.SaveAs(path("DSP_Board_AC.aedt"),True)
 log("saved",len(list(e.GetObjectsInGroup("Solids"))))
except:log(traceback.format_exc(),list(d.GetMessages("","",2))[-5:])
