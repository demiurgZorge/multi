"""Run against tests/server.py in an isolated Blender instance."""
from MICA_Studio import request, wait_job
import base64
from pathlib import Path


def invalid(path,body):
    try:request(path,body)
    except ValueError:return
    raise AssertionError(path)


request('door',{})
request('frame/25',{})
cam=request('camera')
lights=request('lights')
invalid('camera',dict(position=[0,0,0],target=[0,0,0]))
invalid('lights',dict(name='extra',energy=-1))
invalid('render',dict(width=301))
invalid('snapshot',dict(path='outside'))
assert request('camera')==cam and request('lights')==lights
request('camera',dict(position=[3,-4,2],target=[0,-.3,1],type='PERSP',lens=48))
request('lights',dict(name='extra',position=[-1,-2,3],energy=150,color=[1,.65,.3]))
assert len(request('lights'))==len(lights)+1
photo=request('snapshot',dict(frame=25,width=480,height=270,samples=2))
print(photo,flush=True)
print(request('status'),flush=True)
photo=wait_job(photo,90)
image=base64.b64decode(request('jobs/'+photo['id']+'/image')['base64'])
assert image.startswith(b'\x89PNG') and image==Path(photo['path']).read_bytes()
assert request('status')['frame']==25
keys=[dict(position=[x,-4,2],target=[0,-.3,1],frame=f) for x,f in [(3,20),(1,26)]]
request('camera',dict(keys=keys))
request('frame/20',{})
assert request('camera')['position']==[3,-4,2]
request('frame/26',{})
assert request('camera')['position']==[1,-4,2]
film=request('render',dict(start=20,end=26,width=320,height=180,samples=1))
invalid('render',{})
assert request('camera',dict(reset=True))['name']==cam['name']
assert len(request('lights',dict(reset=True)))==len(lights)
request('hello',{})
video=wait_job(film,90)
assert video['completed']==7 and Path(video['path']).read_bytes()[4:8]==b'ftyp'
print(video,flush=True)
cancel=request('render',{})
assert request('jobs/'+cancel['id']+'/cancel',{})['state']=='cancelled'
assert not Path(cancel['path']).exists()
stock=wait_job(request('snapshot',dict(frame=12,width=320,height=180,samples=1)),90)
assert stock['scene']!=photo['scene'] and stock['bytes']>1000
print(stock,flush=True)
print('PASS cinema',flush=True)
request('shutdown',{})
