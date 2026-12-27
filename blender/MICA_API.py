"""MICA local API. Blender: Text > Open > Alt+P. CLI: python MICA_API.py walk
HTTP: 127.0.0.1:8765. X-MICA-Key: contents of ~/.mica-api-key.
GET /status, /motions, /pose. POST /walk etc., /frame/12, /play,
 /pause, /stop, /shutdown. Commands without a body, no external packages.
"""
import sys, os, json, time, secrets, socket
from pathlib import Path
PORT=8765
KEYPATH=Path.home()/'.mica-api-key'
def cli():
    import urllib.request as http
    import urllib.error
    cmd='/'.join(sys.argv[1:]) or 'status'
    if cmd in ('-h','--help','help'):
        print(__doc__);return
    try:
        req=http.Request('http://127.0.0.1:%d/%s'%(PORT,cmd),
            headers={'X-MICA-Key':KEYPATH.read_text().strip()},
            method='GET' if cmd in ('status','motions','pose') else 'POST')
        with http.build_opener(http.ProxyHandler({})).open(req,timeout=5) as ans:
            print(json.dumps(json.load(ans),ensure_ascii=False,indent=2))
    except urllib.error.HTTPError as exc:
        raise SystemExit(exc.read().decode('utf-8'))
    except OSError as exc:
        raise SystemExit('Run MICA_API.py in Blender first. '+str(exc))
if __name__=='__main__' and 'bpy' not in sys.modules:
    cli()
    raise SystemExit(0)
"""MICA 01 • 16 fps. Open the original .blend, Text > Open, Alt+P.
3D Viewport > N > MICA. The original action is retained. No auto-save.
Axes in armature space: +X anatomical left, -Y forward, +Z up.
"""
import bpy
from math import sin,cos,pi,sqrt,radians
from mathutils import Vector as V, Quaternion as Q

def find_mica():
    required={'root','pelvis','spine','chest','neck','head'} | {
        name+suffix for name in ('thigh','shin','foot','clavicle','upper_arm','forearm','hand')
        for suffix in ('.L','.R')}
    current=bpy.context.scene
    candidates={}
    for scene in [current]+[s for s in bpy.data.scenes if s!=current]:
        for obj in scene.objects:
            if obj.type=='ARMATURE' and obj.pose and required.issubset(obj.pose.bones.keys()):
                candidates.setdefault(obj.as_pointer(),(scene,obj))
    pairs=list(candidates.values())
    if not pairs:
        raise RuntimeError("В этом файле нет скелета с костями MICA. Откройте MICA_01.blend или MICA_Motions.blend.")
    local=[p for p in pairs if p[0]==current]
    active=bpy.context.active_object
    while active and active.type!='ARMATURE':
        active=active.parent
    chosen=[p for p in local if p[1]==active] or local or pairs
    if len(chosen)!=1:
        raise RuntimeError("Найдено несколько скелетов. Выберите робота в его сцене и повторите Alt+P.")
    scene,robot=chosen[0]
    if scene!=current:
        bpy.context.window.scene=scene
    print("MICA:",scene.name,robot.name)
    return scene,robot
S,R=find_mica()
B=R.data.bones
P=R.pose.bones
A=R.animation_data_create()
if A.use_tweak_mode: raise RuntimeError("Сначала выйдите из NLA Tweak Mode")
if A.action:
    A.action.use_fake_user=True
    if not A.action.get("mica_generated"):
        R["mica_original"]=A.action.name
        R["mica_range"]=[S.frame_start,S.frame_end,S.render.fps,S.render.fps_base]
        R["mica_slot"]=getattr(A,"action_slot_handle",0)
choices=[('demo','Все движения',0),('walk','Ходьба на месте',64),('run','Бег на месте',40),
         ('walk_go','Ходьба вперёд',64),('run_go','Бег вперёд',40),
         ('squat','Два приседания',64),('up','Прыжок вверх',32),('left','Прыжок влево',32),
         ('right','Прыжок вправо',32),('forward','Прыжок вперёд',32)]
fps=16
jumps={'up':(0,0),'left':(.44,0),'right':(-.44,0),'forward':(0,-.58)}
sequence=['walk','run','squat','up','left','right','forward']
duration={k:n for k,_,n in choices}
duration['demo']=sum(duration[k] for k in sequence)
labels={k:l for k,l,n in choices}
def clip(x):return max(0,min(1,x))
def smooth(x):
    x=clip(x);return x*x*(3-2*x)
def curve(t,pts):
    for (x,a),(y,b) in zip(pts,pts[1:]):
        if t<=y:return a+(b-a)*smooth((t-x)/(y-x))
    return pts[-1][1]
def X(a):return Q((1,0,0),radians(a))
def Y(a):return Q((0,1,0),radians(a))
def Z(a):return Q((0,0,1),radians(a))
rest={b.name:b.matrix_local.to_quaternion() for b in B}
sides=[(1,'.L'),(-1,'.R')]
def pose(k,t):
    # Displacements are measured from neutral ankle positions.
    root=V((0,0,0));feet={j:V((0,0,0)) for j,_ in sides}
    tilt={1:0,-1:0};swing=twist=lean=lift=roll=0.
    spread=9;elbow=13
    if k.startswith(('walk','run')):
        run=k.startswith('run');h=6 if run else 10
        stride=.68 if run else .39
        u=(t-2)/h
        # Smooth the first and last step. Every stance has a fixed world anchor.
        def pos(x):
            x=max(0,min(x,6))
            return stride*(x*x/2 if x<1 else (5-(6-x)**2/2 if x>5 else x-.5))
        c=pos(u);weight=smooth(u)*smooth(6-u)
        root.y=-c
        root.x=(.028 if run else .049)*weight*cos(pi*u)
        root.z=weight*((-.049-.057*cos(2*pi*u)) if run else (-.034+.019*cos(2*pi*u)))
        swing=weight*sin(pi*u)*(39 if run else 23)
        twist=-swing*.17;lean=weight*(14 if run else 5)
        elbow+=weight*(61 if run else 10)
        half=1.9/6 if run else .58
        for j,side in sides:
            shift=0 if j==1 else 1
            prev=2*((u-shift-half)//2)+shift
            q=clip((u-prev-half)/(2-2*half))
            lo=pos(prev);hi=pos(prev+2)
            amount=clip((hi-lo)/stride)
            feet[j].y=-lo-(hi-lo)*smooth(q)
            feet[j].z=amount*(sin(pi*q)**2)*((.218+.095*cos(pi*q)) if run else .086)
            tilt[j]=amount*(sin(pi*q)**2)*((27+27*cos(pi*q)) if run else 10*cos(pi*q))
        if not k.endswith('_go'):
            root.y+=c
            for v in feet.values():v.y+=c
    elif k=='squat':
        a=curve(t%32,[(0,0),(13,1),(17,1),(31,0)])
        root.z=-.318*a;root.y=.162*a
        lean=30*a;lift=86*a;elbow-=7*a
    else:
        dx,dy=jumps[k];v=V((dx,dy,0));p=clip((t-10)/8)
        w=curve(t,[(0,0),(7,-.10),(10,.07),(18,.93),(22,1.09),(31,1)])
        if 10<=t<=18:w=.07+.86*p
        root=v*w
        crouch=curve(t,[(0,0),(7,1),(10,0),(18,0),(21,.84),(31,0)])
        height=4.905*p*(1-p)*(.5**2)
        root.z=height-.245*crouch
        root.y+=.114*crouch
        lean=26*crouch+(9 if dy else 3)*sin(pi*p)
        roll=dx*curve(t,[(0,0),(7,-12),(11,12),(19,-10),(31,0)])
        lift=curve(t,[(0,0),(6,-39),(12,96),(15,103),(21,39),(31,0)])
        spread+=curve(t,[(0,0),(7,6),(13,28),(20,17),(31,0)])
        for j,_ in sides:
            feet[j]=v*p;feet[j].z=height+.115*sin(pi*p)**2
            tilt[j]=23*sin(pi*p)**2
    # Lower the hips just enough to keep both targets reachable.
    for j,side in sides:
        delta=B['foot'+side].head_local+feet[j]-B['thigh'+side].head_local
        L=B['thigh'+side].length+B['shin'+side].length-.00055
        root.z=min(root.z,delta.z+sqrt(max(0,L*L-(delta.x-root.x)**2-(delta.y-root.y)**2)))
    world={'root':Q(),'pelvis':Q(),'spine':X(lean*.52)@Z(twist*.5),
           'chest':Z(twist)@Y(roll)@X(lean),'neck':X(lean*.42),'head':X(lean*.2)@Y(roll*.4)}
    for j,side in sides:
        t0=B['thigh'+side];t1=B['shin'+side]
        d=B['foot'+side].head_local+feet[j]-t0.head_local-root
        axis=d.normalized();pole=V((j*.12,-1,0))
        pole=(pole-axis*axis.dot(pole)).normalized()
        along=(t0.length**2-t1.length**2+d.length_squared)/(2*d.length)
        knee=axis*along+pole*sqrt(max(0,t0.length**2-along**2))
        world['thigh'+side]=(t0.tail_local-t0.head_local).rotation_difference(knee)
        world['shin'+side]=(t1.tail_local-t1.head_local).rotation_difference(d-knee)
        world['foot'+side]=X(tilt[j])
        world['clavicle'+side]=world['chest']
        arm=lift+j*swing
        for name,angle,base in [('upper_arm',arm-4,28),('forearm',arm+elbow-12,26),('hand',arm+elbow-7,20)]:
            world[name+side]=Z(twist*.65)@X(-angle)@Y(j*(base-spread))
    rotations={}
    for name,q in world.items():
        parent=B[name].parent
        rel=world[parent.name].inverted()@q if parent else q
        rotations[name]=rest[name].inverted()@rel@rest[name]
    return rest['root'].inverted()@root,rotations
def at(k,f):
    if k!='demo':return pose(k,f)
    offset=V((0,0,0))
    for part in sequence:
        if f<duration[part] or part==sequence[-1]:
            loc,rot=pose(part,f)
            return loc+rest['root'].inverted()@offset,rot
        f-=duration[part]
        if part in jumps:offset+=V((*jumps[part],0))
def reset():
    for b in P:
        b.rotation_mode='QUATERNION'
        b.rotation_quaternion=Q();b.location=(0,0,0);b.scale=(1,1,1)
def bake(k):
    action=bpy.data.actions.new('MICA • '+labels[k])
    action.use_fake_user=True;action['mica_generated']=k
    A.action=action
    if bpy.app.version >= (4,4,0) and not A.action_slot:
        A.action_slot=action.slots.new('OBJECT',R.name)
    reset()
    last={}
    for f in range(duration[k]+1):
        loc,rots=at(k,f)
        P['root'].location=loc
        P['root'].keyframe_insert(data_path='location',frame=f+1,group='root')
        for name,q in rots.items():
            if name in last and last[name].dot(q)<0:q.negate()
            last[name]=q
            b=P[name];b.rotation_quaternion=q
            b.keyframe_insert(data_path='rotation_quaternion',frame=f+1,group=name)
        if f==0:
            for b in P:
                if b.name not in rots:b.keyframe_insert(data_path='rotation_quaternion',frame=1,group=b.name)
    action['slot']=getattr(A,'action_slot_handle',0)
    return action
def select(k):
    original=k=='original'
    action=bpy.data.actions.get(R.get('mica_original','') if original else R.get('motion_'+k,''))
    if not action:raise ValueError("Нет записи движения")
    A.action=action
    if hasattr(A,'action_slot_handle'):
        slot=R.get('mica_slot',0) if original else action.get('slot',0)
        if slot:A.action_slot_handle=slot
        elif len(action.slots)==1:A.action_slot=action.slots[0]
    reset()
    a,b,rate,base=R['mica_range'] if original else [1,duration[k],16,1]
    S.frame_start=int(a);S.frame_end=int(b);S.render.fps=int(rate);S.render.fps_base=base
    S.use_preview_range=False;S.frame_set(int(a))
    R['motion_current']=k
class MICA_OT_Choose(bpy.types.Operator):
    bl_idname='mica.choose_motion'
    bl_label='Переключить движение'
    bl_options={'UNDO'}
    motion:bpy.props.StringProperty()
    def execute(self,context):
        select(self.motion)
        return {'FINISHED'}
class MICA_PT_Motion(bpy.types.Panel):
    bl_idname='MICA_PT_Motion'
    bl_label='MICA 01 • Движения'
    bl_category='MICA'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    @classmethod
    def poll(cls,context):
        return context.scene==S and context.scene.objects.get(R.name)==R
    def draw(self,context):
        col=self.layout.column(align=True)
        for k,label,_ in choices+[('original','Исходный взмах',0)]:
            if k in ('walk','walk_go','squat','up','original'):col.separator()
            col.operator('mica.choose_motion',text=label,depress=R.get('motion_current')==k).motion=k
        col.separator();col.label(text='Пробел — старт / пауза')
        col.label(text='Стороны от лица робота')
for k,_,_ in choices:
    existing=bpy.data.actions.get(R.get('motion_'+k,''))
    if not existing or existing.get('mica_generated')!=k:
        R['motion_'+k]=bake(k).name
select('demo')
for cls in (MICA_OT_Choose,MICA_PT_Motion):
    prev=getattr(bpy.types,cls.__name__,None)
    if prev:bpy.utils.unregister_class(prev)
    bpy.utils.register_class(cls)
if not bpy.app.background:
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':area.spaces.active.show_region_ui=True
print('MICA: готово. 3D View > N > MICA')
# All Blender operations and nonblocking I/O run on the main thread.
class LocalMica:
    def __init__(self):
        self.playing=False
        self.clients={}
        self.server=socket.socket()
        if os.name=='nt':
            self.server.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        else:
            self.server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        self.server.bind(('127.0.0.1',PORT))
        self.server.listen(8)
        self.server.setblocking(False)
        self.key=secrets.token_hex(24)
        with open(KEYPATH,'w',opener=lambda p,f:os.open(p,f,0o600)) as file:
            file.write(self.key)
        self.tickfn=self.tick
        self.cleanup=self.close
        self.quit=False
        bpy.app.handlers.load_pre.append(self.cleanup)
        bpy.app.timers.register(self.tickfn,first_interval=.01)
    def close(self,*args):
        self.quit=True
        self.server.close()
        for c in list(self.clients):self.drop(c)
        if bpy.app.timers.is_registered(self.tickfn) and not args==('timer',):
            bpy.app.timers.unregister(self.tickfn)
        if self.cleanup in bpy.app.handlers.load_pre:bpy.app.handlers.load_pre.remove(self.cleanup)
        if bpy.app.driver_namespace.get('_mica_api') is self:bpy.app.driver_namespace.pop('_mica_api')
        try:
            if KEYPATH.read_text()==self.key:KEYPATH.unlink()
        except OSError:pass
    def drop(self,c):
        self.clients.pop(c,None)
        c.close()
    def status(self):
        return dict(robot=R.name,motion=R.get('motion_current','original'),frame=S.frame_current,
                    fps=S.render.fps/S.render.fps_base,end=S.frame_end,playing=self.playing)
    def play(self):
        self.start=time.monotonic()
        self.first=S.frame_current
        self.playing=True
    def command(self,raw):
        parts=raw.decode('latin1').split('\r\n')
        method,path,_=parts[0].split()
        headers={}
        for line in parts[1:]:
            key,value=line.split(':',1)
            headers[key.lower()]=value.strip()
        if headers.get('host') not in ('127.0.0.1:'+str(PORT),'localhost:'+str(PORT)) or 'origin' in headers or not secrets.compare_digest(headers.get('x-mica-key','').encode(),self.key.encode()):
            return 403,{'error':'Use local CLI or X-MICA-Key'}
        name=path[1:]
        if method=='GET':
            if name=='status':return 200,self.status()
            if name=='motions':return 200,{**labels,'original':'Исходный взмах'}
            if name=='pose':
                bpy.context.view_layer.update()
                return 200,dict(**self.status(),space='world',bones={b.name:dict(head=list(R.matrix_world@b.head),tail=list(R.matrix_world@b.tail),matrix=[list(row) for row in R.matrix_world@b.matrix]) for b in P})
        if method!='POST':return 404,{'error':'Unknown route'}
        if name=='shutdown':
            self.quit=True;return 200,{'server':'stopping'}
        if name not in labels and name not in ['original','play','stop','pause'] and not name.startswith('frame/'):
            return 404,{'error':'See GET /motions'}
        if name.startswith('frame/'):
            frame=int(name[6:])
            if not S.frame_start<=frame<=S.frame_end:return 400,{'error':'Frame outside action'}
        if bpy.context.scene!=S or R.mode=='EDIT':return 409,{'error':'Switch to MICA scene and Object Mode'}
        if not bpy.app.background and bpy.context.screen and bpy.context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        self.playing=False
        if name in labels or name=='original':
            select(name);self.play()
        elif name.startswith('frame/'):S.frame_set(frame)
        elif name=='stop':S.frame_set(S.frame_start)
        elif name=='play':
            if S.frame_current>=S.frame_end:S.frame_set(S.frame_start)
            self.play()
        return 200,self.status()
    def tick(self):
        try:
            return self.poll()
        except Exception as exc:
            print('MICA API stopped:',exc)
            self.close('timer')
            return None
    def poll(self):
        if self.quit:
            self.close('timer');return None
        if self.playing:
            f=self.first+int((time.monotonic()-self.start)*S.render.fps/S.render.fps_base)
            if f>=S.frame_end:self.playing=False
            if S.frame_current!=f:S.frame_set(min(f,S.frame_end))
        for _ in range(4):
            if len(self.clients)>=8:break
            try:c,_=self.server.accept()
            except BlockingIOError:break
            c.setblocking(False)
            self.clients[c]=[time.monotonic(),b'',None]
        for c,(at,data,out) in list(self.clients.items()):
            if time.monotonic()-at>3:self.drop(c);continue
            try:
                if out is None:
                    chunk=c.recv(8192)
                    if not chunk:self.drop(c);continue
                    data+=chunk
                    if len(data)>16384:self.drop(c);continue
                    if b'\r\n\r\n' not in data:
                        self.clients[c][1]=data;continue
                    try:code,obj=self.command(data.split(b'\r\n\r\n',1)[0])
                    except (ValueError,TypeError) as exc:code,obj=400,{'error':str(exc)}
                    except Exception as exc:code,obj=500,{'error':str(exc)}
                    payload=json.dumps(obj).encode()
                    out=('HTTP/1.1 %d %s\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: %d\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n'%(code,'OK' if code==200 else 'Error',len(payload))).encode()+payload
                    self.clients[c][2]=out
                rest=out[c.send(out):]
                if not rest:self.drop(c)
                else:self.clients[c][2]=rest
            except BlockingIOError:continue
            except OSError:self.drop(c)
        return .016 if self.playing or self.clients else .045
previous=bpy.app.driver_namespace.get('_mica_api')
if previous:previous.close()
bpy.app.driver_namespace['_mica_api']=LocalMica()
print('MICA API: http://127.0.0.1:8765')
