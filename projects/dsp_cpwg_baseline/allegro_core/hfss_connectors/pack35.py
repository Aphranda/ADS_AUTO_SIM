from pathlib import Path
import hashlib,zipfile,csv,ast,json
base=Path('Staging')
pairs=list(csv.reader((base/'pairs.csv').open(encoding='utf-8-sig')))[1:]
fn=['All128','NEXT','FEXT']+['Pair_%02d_%s'%(i+1,r[0]) for i,r in enumerate(pairs)]
assert len(fn)==len(set(fn))==35
files=[base/(a+'.aedt') for a in fn]
logs={}
for f in ['generate.log.txt','prepare2.txt','optstage.txt']:
 for line in (base/f).read_text().splitlines():
  a=ast.literal_eval(line)
  if a[0]=='writing':logs[a[1]]=a[2:4]
  if a[0]=='saved':assert logs[a[1]]==((4,2) if a[1].startswith('Pair_') else (128,64))
assert all(a in logs for a in fn)
files+=[base/'pairs.csv',base/'ports.json',Path('board_rf_ports.csv'),Path('port_map.csv'),Path('server_audit.txt'),Path('readbase.txt'),Path('ServerGuide.md'),Path('OSFP.a3dcomp')]
with zipfile.ZipFile('HFSS_Server_35.zip','w',zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
 manifest=[]
 for i,f in enumerate(files):
  assert f.exists()
  with f.open('rb') as s: digest=hashlib.file_digest(s,'sha256').hexdigest()
  z.write(f,f.name)
  manifest.append(digest+'  '+f.name)
  print(i+1,f,flush=True)
 z.writestr('SHA256SUMS.txt','\n'.join(manifest)+'\n')
with zipfile.ZipFile('HFSS_Server_35.zip') as z:
 assert len([f for f in z.namelist() if f.endswith('.aedt')])==35
 assert z.testzip() is None
print('CRC OK',flush=True)
