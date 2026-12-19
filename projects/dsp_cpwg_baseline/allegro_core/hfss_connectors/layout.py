import os,traceback
from ansys.aedt.core import Hfss3dLayout
from pathlib import Path
print('starting')
a=Hfss3dLayout(project=str(Path('PCB.aedb/edb.def').resolve()),version="2026.1",non_graphical=True,new_desktop=True,close_on_exit=True)
try:
 print('active',a.project_name,a.design_name,a.project_file)
 a.save_project()
 s=a.create_setup(name='BoardExport')
 a.save_project()
 print('setup',s)
 print('export',s.export_to_hfss(str(Path('PCB3D.aedt').resolve())))
finally:a.release_desktop(True,True)
