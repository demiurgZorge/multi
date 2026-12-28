"""Single worker, separate scene snapshot, bounded job history and generated output names."""
import base64
import shutil
import subprocess
import tempfile


class RenderJobs:
    def __init__(self):
        self.jobs={}
        self.active=None

    def poll(self):
        if not self.active:return
        process,folder,job=self.active
        if job['device'] is None and (folder/'device.json').exists():
            job.update(json.loads((folder/'device.json').read_text(encoding='utf8')))
        try:
            frame=int((folder/'progress').read_text())
            job['completed']=max(0,min(frame-job['start']+1,job['total']))
        except (ValueError,OSError):pass
        code=process.poll()
        if code is None:return
        path=Path(job['path'])
        try:
            if code or not (folder/('done'+path.suffix)).exists():
                with (folder/'render.log').open('rb') as log:
                    log.seek(max(0,log.seek(0,2)-1500))
                    raise RuntimeError(log.read().decode('utf8','replace') or 'Blender exited '+str(code))
            (folder/('done'+path.suffix)).replace(path)
            job.update(state='done',completed=job['total'],bytes=path.stat().st_size)
        except Exception as exc:
            job.update(state='failed',error=str(exc))
        finally:
            self.active=None
            shutil.rmtree(folder,ignore_errors=True)

    def cancel(self):
        if not self.active:return
        proc,folder,job=self.active
        proc.kill()
        proc.wait()
        job['state']='cancelled'
        self.active=None
        shutil.rmtree(folder,ignore_errors=True)

    def submit(self,kind,body):
        video=kind=='render'
        check(body,'width height samples device '+('start end' if video else 'frame'))
        device=body.get('device',os.environ.get('MICA_DEVICE','AUTO'))
        if not isinstance(device,str) or device.upper() not in ('CPU','AUTO','OPTIX','CUDA','HIP','METAL','ONEAPI'):
            raise ValueError('device: AUTO, CPU, OPTIX, CUDA, HIP, METAL or ONEAPI')
        device=device.upper()
        if self.active:return 409,dict(error='Renderer busy',id=self.active[2]['id'])
        if not S.camera:raise ValueError('Scene has no camera')
        start=scene_frame(body.get('start',S.frame_start) if video else body.get('frame',S.frame_current))
        end=scene_frame(body.get('end',S.frame_end)) if video else start
        if not 1<=end-start+1<=1920:raise ValueError('Use 1..1920 frames')
        w=whole(body.get('width',960),64,3840,'width')
        h=whole(body.get('height',540),64,2160,'height')
        if video and (w%2 or h%2):raise ValueError('H.264 dimensions must be even')
        samples=whole(body.get('samples',12 if video else 4),1,256,'samples')
        out=Path(os.environ.get('MICA_OUTPUT') or ROOT/'renders').expanduser().resolve()
        out.mkdir(parents=True,exist_ok=True)
        key=secrets.token_hex(10)
        job=dict(requested_device=device,device=None,devices=[],id=key,kind=kind,state='running',scene=S.name,start=start,end=end,
                 width=w,height=h,samples=samples,fps=S.render.fps/S.render.fps_base,
                 completed=0,total=end-start+1,path=str(out/(key+('.mp4' if video else '.png'))))
        folder=Path(tempfile.mkdtemp(prefix='.mica-',dir=out))
        try:
            blend=folder/'scene.blend'
            bpy.data.libraries.write(str(blend),{S},path_remap='ABSOLUTE',fake_user=True)
            (folder/'job.json').write_text(json.dumps(job),encoding='utf8')
            args=[bpy.app.binary_path,'--background','--factory-startup','--disable-autoexec',
                  str(blend),'--python-exit-code','1','--python',str(ROOT/'blender/render_worker.py'),'--',str(folder)]
            if device!='AUTO':
                args[-1:-1]=['--cycles-device',device]
            with (folder/'render.log').open('wb') as log:
                process=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        except Exception:
            shutil.rmtree(folder,ignore_errors=True)
            raise
        self.active=process,folder,job
        self.jobs[key]=job
        if len(self.jobs)>64:self.jobs.pop(next(iter(self.jobs)))
        return 202,job

    def query(self,method,name):
        parts=name.split('/')
        if method=='GET' and name=='jobs':return 200,list(self.jobs.values())
        if len(parts)<2 or parts[1] not in self.jobs:return 404,dict(error='Unknown job')
        job=self.jobs[parts[1]]
        if method=='GET' and len(parts)==2:return 200,job
        if method=='POST' and parts[2:]==['cancel']:
            if job['state']=='running':self.cancel()
            return 200,job
        if method=='GET' and parts[2:]==['image']:
            if job['state']!='done' or job['kind']!='snapshot':return 409,dict(error='PNG not ready')
            path=Path(job['path'])
            if path.is_symlink() or not path.is_file():return 404,dict(error='Missing PNG')
            return 200,dict(mime='image/png',base64=base64.b64encode(path.read_bytes()).decode('ascii'))
        return 404,dict(error='Unknown job operation')
