import sys, time; sys.path.insert(0, r'D:\Work\ADS_AUTO_SIM\src')
from ansys.aedt.core import Hfss3dLayout, settings
settings.use_grpc_api = False
t0 = time.time()
print('open start', flush=True)
app = Hfss3dLayout(project=r'D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\golden\run\cutout\TX1.aedb',
                   version='2026.1', non_graphical=True, new_desktop=True, close_on_exit=True)
print('opened', round(time.time()-t0,1), 'ports', app.port_list, flush=True)
print('validate', app.odesign.ValidateCircuit(), round(time.time()-t0,1), flush=True)
try: app.release_desktop(True, True)
except Exception: pass
print('closed', round(time.time()-t0,1), flush=True)