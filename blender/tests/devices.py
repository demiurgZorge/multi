"""Run python -m tests.devices against tests/server.py."""
import time
from MICA_Studio import request
from types import SimpleNamespace as Obj
from pathlib import Path
import runpy

choose=runpy.run_path(str(Path(__file__).resolve().parents[1]/'blender/cycles_device.py'))['select_device']
scene=Obj(cycles=Obj(device='CPU'))
prefs=Obj(devices=[Obj(type=k,use=True,name=k+' test') for k in ('CPU','CUDA','OPTIX')])
prefs.get_devices_for_type=lambda kind:prefs.devices
assert choose(scene,prefs,'AUTO')['device']=='OPTIX'
assert [d.use for d in prefs.devices]==[False,False,True]
assert scene.cycles.device=='GPU'
assert choose(scene,prefs,'CUDA')['device']=='CUDA'
assert [d.use for d in prefs.devices]==[False,True,False]
try:request('snapshot',dict(device='BAD'))
except ValueError:pass
else:raise AssertionError('invalid device accepted')
for kind,backend in [('render','CPU'),('snapshot','AUTO'),('snapshot','OPTIX')]:
    data=dict(width=128,height=96,samples=1,device=backend)
    if kind=='render':data.update(start=1,end=2)
    job=request(kind,data)
    while job['state']=='running':
        time.sleep(.3)
        job=request('jobs/'+job['id'])
    print(job,flush=True)
    if backend=='OPTIX' and job['state']=='failed':
        assert 'CPU fallback disabled' in job['error']
    else:
        assert job['state']=='done' and job['devices']
        if backend!='AUTO':assert job['device']==backend
request('shutdown',{})
