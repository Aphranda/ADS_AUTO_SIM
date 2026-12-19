plan=json.load(open(path('plan.json')))
def mm(v):return "%.12fmm"%v
def at(x,y,z):
 return [n for n in e.GetBodyNamesByPosition(["NAME:Parameters","XPosition:=",mm(x),"YPosition:=",mm(y),"ZPosition:=",mm(z)]) if n!="Domain" and not n.endswith("_t_fill") and not n.startswith("UNNAMED")]
def check_model():
 solids=set(objects('Solids'))
 sheets=set(objects('Sheets'))
 ex=list(b.GetExcitations())
 bn=list(b.GetBoundaries())
 cfg=des.GetChildObject('Design Settings')
 flags=[cfg.GetPropValue(k) for k in ['MaterialOverride','SkipIntersection','EntityChecks']]
 vias=set(n for n in solids if n.startswith("via_"))
 solder=list(e.GetObjectsByMaterial("Solder Lead-Free Sn-3.5Ag-0.7Cu"))
 comps=list(e.Get3DComponentDefinitionNames())
 setup1=des.GetChildObject("Analysis").GetChildObject("Test1GHz")
 freq=setup1.GetPropValue("Solution Freq")
 log("summary",len(solids),len(vias),len(solder),comps,flags,ex,bn,freq,time.ctime())
 assert set(plan['keep'])==solids
 assert set(plan['ports'])==sheets
 assert set(x.split(':')[0] for x in ex[::2])==sheets and len(ex)==8
 assert not bn.count('Lumped RLC') and flags==[True,False,'Strict']
 assert vias==set(plan['kept_vias']) and len(solder)==51 and len(comps)==1
 assert str(freq) in ['1GHz','1000MHz','1.0GHz']
 assert len([n for n in solids if n.startswith('KEEP_')])==122
 for name in ["DSPPORT_D2","DSPPORT_D1","MCB_TX1N","MCB_TX1P"]:
  a,c=plan["links"][name]
  u=at(*[x+(x-y)*.02 for x,y in zip(a,c)])
  v=at(*[y+(y-x)*.02 for x,y in zip(a,c)])
  if name.startswith('MCB'):
   t=1 if a[2]>c[2] else -1
   u,v=at(a[0],a[1]+.01,a[2]+.005*t),at(c[0],c[1]+.01,c[2]-.004*t)
  log('port',name,u,v)
  assert len(u)==1 and v and not set(u).intersection(v)
  if name.startswith('MCB'):assert "KEEP_137" in v and "KEEP_"+name[4:] in u
 for pin,x,y,cu in plan["dsp"]:
  u,v,w=at(x,y,1.025),at(x,y,1.14),at(x,y,1.2495)
  assert u==[cu] and len(v)==len(w)==1 and v[0] in solder and w[0] in plan["ball_parts"],(pin,u,v,w)
 log("verified ball stacks",len(solder))
 for x,y,cu,via,inner in plan['signals']:
  u,v,w=at(x,y,1.025),at(x,y,.98),at(x,y,.4605)
  log("signal",x,y,u,v,w)
  assert cu in u and via in v and inner in w
 for pin,x,y,cu in plan['contacts']:
  u,v=at(x,y,1.025),at(x,y,1.047)
  assert cu in u and any('terminal_VISIBLE' in s for s in v),(pin,u,v)
 log("verified contacts",len(plan["contacts"]))
log("removing",len(plan["remove"]),time.ctime())
assert len(objects('Solids'))==4498
assert set(objects("Sheets"))==set(plan["sheets"]+plan["ports"])
b.DeleteBoundaries(plan['loads'])
log("removed loads")
e.Delete(["NAME:Selections","Selections:=",",".join(plan['sheets'])])
log("removed sheets")
e.Delete(["NAME:Selections","Selections:=",",".join(plan['remove'])])
log("removed solids",len(objects('Solids')),time.ctime())
p.Save()
log("saved",time.ctime())
check_model()
d.CloseProject(p.GetName())
log("reopening",time.ctime())
p=d.OpenProject(path("RX1_Slim.aedt"))
setup()
check_model()
log("REOPEN OK",time.ctime())
