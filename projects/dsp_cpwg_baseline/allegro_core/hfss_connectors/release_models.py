"""Assemble the board handoff without changing any AEDT project."""
from pathlib import Path
import hashlib, zipfile, time
H=Path(__file__).resolve().parent
S=H/'SlimRX1'
W=S/'Wideband'
R=H/'Release_20261219_R2'
R.mkdir(exist_ok=True)
full=R/'BCM87803_HFSS_Complete.zip'
slim=R/'RX1_Slim_56GHz.zip'
pdf=H.parents[3]/'docs/dsp_sim/BCM87803_HFSS_Models.pdf'
def require(x,n):
    if not x:raise RuntimeError(n)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def archive(p,files):
    require(not p.exists(),p)
    pending=p.with_suffix('.partial')
    sums={}
    with zipfile.ZipFile(pending,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for name,src in files.items():
            require(src.is_file() and '..' not in name and not name.startswith('/'),name)
            sums[name]=digest(src)
            z.write(src,name)
        z.writestr('SHA256SUMS.txt',''.join(f'{v}  {k}\n' for k,v in sums.items()))
    print('verifying',p.name,len(sums),flush=True)
    with zipfile.ZipFile(pending) as z:
        require(len(z.namelist())==len(sums)+1,'extra files')
        for line in z.read('SHA256SUMS.txt').decode().splitlines():
            h,k=line.split('  ',1)
            with z.open(k) as f:require(hashlib.file_digest(f,'sha256').hexdigest()==h==sums[k],k)
    pending.rename(p)
    sha=digest(p)
    p.with_suffix('.zip.sha256').write_text(sha+'  '+p.name+'\n',encoding='ascii')
    print('verified',p.name,p.stat().st_size,len(sums),sha,flush=True)

def release():
    log=W/'wideband_readback.txt'
    require("('REOPEN OK'," in log.read_text() and not (W/'RX1_Slim_56GHz.aedt.lock').exists(),'Await successful AEDT reopen')
    wide={f:W/f for f in ['RX1_Slim_56GHz.aedt','wideband_readback.txt','README.md','RX1_ports.csv']}
    wide.update({f:S/f for f in ['via_selection.png','via_selection.csv','slim.log.txt']})
    wide['OSFP.a3dcomp']=H/'OSFP.a3dcomp'
    wide[pdf.name]=pdf
    if not slim.exists():archive(slim,wide)
    files={'README.md':R/'README.md',pdf.name:pdf}
    files.update({'01_RX1_Slim_Wideband/'+n:s for n,s in wide.items() if s!=pdf})
    for f in ['RX1_Slim.aedt','README.md','Run.ps1','solve_template.py','check_rx.py','via_selection.csv','via_selection.png','slim.log.txt']:
        files['02_RX1_Slim_1GHz/'+f]=S/f
    for f in ['RX1_1GHz.aedt','README.md','Run.ps1','solve_template.py','check_rx.py']:
        files['03_RX1_Full_1GHz/'+f]=H/'PilotTransfer'/f
    for folder in ['02_RX1_Slim_1GHz','03_RX1_Full_1GHz']:files[folder+'/OSFP.a3dcomp']=H/'OSFP.a3dcomp'
    with zipfile.ZipFile(H/'HFSS_Server_35.zip') as z:
        manifest=[s.split('  ',1) for s in z.read('SHA256SUMS.txt').decode().splitlines()]
        require(len(manifest)==43,'manifest')
        for hashval,name in manifest:
            src=(H/'Staging'/name if name.endswith('.aedt') or name in ('pairs.csv','ports.json') else H/name)
            require(digest(src)==hashval,name)
            files['04_Full_Wideband/'+name]=src
    for f in ['J20_Array28.aedt','J20_28GHz.s2p','J20_Array28.s32p','J20_ports.csv','J20_single_ended.csv','J20_differential.csv','J20_xtalk.csv','RF_notes.md']:
        files['05_J20_Solved_28GHz/'+f]=H/f
    for f in (H/'J20_Array28.aedtresults').rglob('*'):
        if f.is_file() and f.suffix.lower() not in ('.tmp','.lock','.semaphore'):
            files['05_J20_Solved_28GHz/'+f.relative_to(H).as_posix()]=f
    for mode,run in [('rect','20261219_120107_788628'),('conformal','20261219_120031_775858')]:
        base=H.parent/'param_runs'/run
        for f in ['variant.brd','result.json','rules.json','reopen/details.txt','reopen/stackup.csv','reopen/readback.csv']:
            files['06_Allegro/'+mode+'/'+f]=base/f
    for f in ['HFSS_paths.csv','hfss_vias.csv','overlap.csv','pin_check.csv','board_ports.txt','portability.txt','master2log.txt']:
        files['07_Checks/'+f]=H/f
    require(sum(n.endswith('.aedt') for n in files)==39,'Expected 38 board projects + J20')
    archive(full,files)
if __name__=='__main__':release()
