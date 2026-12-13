import sys, time; sys.path.insert(0, r'D:\Work\ADS_AUTO_SIM\src')
print('A import start', flush=True)
from ansys.aedt.core import Hfss3dLayout, settings
settings.use_grpc_api = False
print('B open start', flush=True)
t0=time.time()
p = r'D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\golden\run\cutout\TX1.aedb'
app = Hfss3dLayout(project=p, version='2026.1', non_graphical=True, new_desktop=True, close_on_exit=True)
print('C opened', round(time.time()-t0,1), flush=True)
print('D ports', app.port_list, flush=True)
print('E validate', app.odesign.ValidateCircuit(), flush=True)
from simads.hfss import layout_ops
layout_ops.add_setup_sweep(app, 'LOW', fmax_ghz=1.0, points=2, delta_s=0.1)
print('F setup', flush=True)
ok = app.analyze_setup('LOW')
print('G analyze', ok, round(time.time()-t0,1), flush=True)
try:
    layout_ops.export(app, 'LOW', 'SwLOW', r'D:\Work\ADS_AUTO_SIM\projects\dsp_cpwg_baseline\results\golden_TX1.s4p')
    print('H exported', flush=True)
except Exception as exc:
    print('H export failed', type(exc).__name__, str(exc)[:120], flush=True)
try: app.release_desktop(True, True)
except Exception: pass
print('I done', flush=True)