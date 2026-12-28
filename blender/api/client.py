"""MICA Studio 2.0 | Blender Text Editor: Alt+P. No external modules.
     python MICA_Studio.py camera position=[3,-5,2] target=[0,0,1] type=PERSP lens=50
     python MICA_Studio.py lights name=Fill type=AREA energy=200
     python MICA_Studio.py snapshot frame=25 | render door | jobs | job ID | cancel ID
     python MICA_Studio.py gait count=5 | lane 2 swing=32 | gaits
CLI: python MICA_Studio.py demo | walk | wave side=L | motions | status | pose
     python MICA_Studio.py scene scenarios/greeting.json
     python MICA_Studio.py add nod duration=2 reps=2
     python MICA_Studio.py frame 12 | pause | play | stop | original | shutdown
"""
import json,sys,os,socket,time,secrets,math
from pathlib import Path
PORT=8765
KEYPATH=Path.home()/'.mica-api-key'
def request(path,data=None,method=None):
    import urllib.request as http
    import urllib.error
    try:
        req=http.Request('http://127.0.0.1:%d/%s'%(PORT,path),data=None if data is None else json.dumps(data).encode(),
            headers={'X-MICA-Key':KEYPATH.read_text().strip(),'Content-Type':'application/json'},
            method=method or ('GET' if data is None else 'POST'))
        with http.build_opener(http.ProxyHandler({})).open(req,timeout=60) as ans:return json.load(ans)
    except urllib.error.HTTPError as exc:raise ValueError(exc.read().decode()) from None
    except OSError as exc:raise ConnectionError('Run MICA_Studio.py in Blender first. '+str(exc)) from None
def options(args):
    values={}
    for item in args:
        key,raw=item.split('=',1)
        try:values[key]=json.loads(raw)
        except ValueError:values[key]=raw
    return values


def wait_job(job,timeout=3600):
    until=time.monotonic()+timeout
    while job['state']=='running':
        if time.monotonic()>=until:raise TimeoutError('Still rendering '+job['id'])
        time.sleep(.4)
        job=request('jobs/'+job['id'])
    if job['state']!='done':raise RuntimeError(job.get('error',job['state']))
    return job


def cli(args):
    k,*args=args or ['status']
    if k in ['--help','help','-h']:print(__doc__);return
    if k=='gait':out=request('gait',options(args))
    elif k=='gaits':out=request('gait')
    elif k=='lane':
        values=options(args[1:])
        obj={key:values.pop(key) for key in ('style','other','mix') if key in values}
        out=request('gait/'+str(int(args[0])),dict(**obj,params=values))
    elif k in ('camera','lights'):
        out=request(k,options(args) if args else None)
    elif k in ('render','snapshot'):
        if args and '=' not in args[0]:
            demo=args.pop(0)
            if not demo.isidentifier():raise ValueError('Expected example or motion name')
            request(demo,{})
        out=request(k,options(args))
    elif k=='jobs':out=request(k)
    elif k in ('job','cancel','wait'):
        path='jobs/'+args[0]
        out=request(path+'/cancel',{}) if k=='cancel' else request(path)
        if k=='wait':out=wait_job(out)
    elif k in ['scene','validate','compose']:
        out=request('compose' if k=='scene' else k,json.loads(Path(args[0]).read_text(encoding='utf-8-sig')))
    elif k in ['status','motions','timeline','pose','catalog']:out=request(k)
    elif k=='frame':out=request('frame/'+str(int(args[0])),{})
    elif k=='add' or args:
        add=k=='add'
        if add:k=args.pop(0)
        obj={'motion':k,'params':{}}
        for a in args:
            key,v=a.split('=',1)
            try:v=json.loads(v)
            except ValueError:pass
            (obj if key in ('start','duration','weight','fade_in','fade_out','priority','mode') else obj['params'])[key]=v
        out=request('add',obj) if add else request('compose',{'clips':[obj]})
    else:out=request(k,{})
    print(json.dumps(out,ensure_ascii=False,indent=2))
