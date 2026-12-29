"""Bake MICA blocking and edit cameras into a standalone Blender scene."""
import bpy, bmesh, json, math, sys, random
from math import pi, sin, cos, sqrt, radians
from pathlib import Path
from mathutils import Vector as V, Quaternion as Q

base = Path(__file__).resolve().parent
out = base / 'output'
if not bpy.app.background:
    raise RuntimeError('Use a separate Blender process')
bpy.ops.wm.open_mainfile(filepath=str(out / 'Encounter.blend'))
s = bpy.context.scene
cfg = json.loads((base/'timeline.json').read_text(encoding='utf-8-sig'))
s.frame_start, s.frame_end = 1, cfg['frames']
s.render.fps = cfg['fps']
s.render.resolution_x, s.render.resolution_y = cfg['resolution']
s.render.resolution_percentage = 100
actors = [s.objects[n] for n in ('elder','younger','spirit')]
B = actors[0].data.bones
for script in ['primitives','gait']:
    src = base.parents[1] / 'motions' / (script+'.py')
    exec(compile(src.read_text(encoding='utf-8'), str(src), 'exec'),globals())
params = {n:v[-1] for n,v in GAIT_FIELDS.items()}
params.update(cycles=1, lift=9, foot=8, swing=21, sway=2.2, drop=3.6, bounce=1.2)
def event(name,t):
    a,b=cfg['events'][name]
    return smooth((t-a)/(b-a))

def key(ob,frame,**values):
    for prop,value in values.items():
        setattr(ob,prop,value)
        ob.keyframe_insert(data_path=prop,frame=frame)

def travel(t):
    for path in cfg['walks']:
        a,b=path['range']
        if t<=b:
            break
    k=clip((t-a)/(b-a))
    pos=V(path['from']).lerp(V(path['to']),k)
    yaw=path['yaw'][0]+(path['yaw'][1]-path['yaw'][0])*smooth(k)
    move=min(smooth((t-a)/5),smooth((b-t)/5))
    return pos,yaw,move,(pos-V(path['from'])).length,path['stride']

for idx,rig in enumerate(actors[:2]):
    scale=rig.scale.x
    end=rig.location.copy()
    facing=rig.rotation_euler.z
    pose=rig.pose.bones
    restpose={p.name:p.matrix_basis.to_quaternion() for p in pose}
    for t in range(cfg["frames"]):
        frame=t+1
        pos,yaw,weight,dist,stride=travel(t)
        if t<160:
            pos+=V((-.51,-.41,0) if idx else (.08,0,0))
            pos.z=min(0,pos.y*.087)
            angle=radians(yaw)
        else:
            pos=end
            angle=facing
            weight=0
        key(rig,frame,location=pos,rotation_euler=(0,0,angle))
        step=stride*(.92 if idx else 1)
        params.update(stride=step*100/scale,phase=100*idx)
        loc,rot=gait_pose(params,dist/(2*step))
        key(pose['root'],frame,location=loc*weight)
        for name,q in rot.items():
            if name=='root':continue
            if not idx and name in ('upper_arm.R','forearm.R','hand.R','clavicle.R'):
                q=restpose[name]
            value=restpose[name].slerp(q,weight)
            if name=='head':
                turn=(event('look',t)-smooth((t-146)/13))*57 if idx else 0
                look=(smooth((t-246-idx*7)/23)*12 + 6*sin(t*.24)*smooth((t-288)/6)*(1-smooth((t-306)/10)))
                value=value @ local('head',Z(-turn)@X(-look))
            key(pose[name],frame,rotation_quaternion=value)

sp=actors[-1]
destination=sp.location.copy()
size=sp.scale.copy()
for t in range(cfg["frames"]):
    fade=event('appear',t)
    pos=destination+V((.8*(1-fade),0,.048*sin((t-240)*.082)-.25*(1-fade)))
    key(sp,t+1,location=pos,scale=size*max(.00001,fade))
for name in ['upper_arm.R','forearm.R','hand.R']:
    bone=sp.pose.bones[name]
    offered=bone.matrix_basis.to_quaternion()
    for t in range(cfg["frames"]):
        key(bone,t+1,rotation_quaternion=Q().slerp(offered,event('offer',t)))
flame=next(o for o in s.objects if o.type=='MESH' and o.data.materials[0].name=='Fire')
initial=flame.scale.copy()
light=s.objects['Torch glow'].data
rng=random.Random(24)
for t in range(cfg["frames"]):
    strength=event('ignite',t)*(1-event('extinguish',t))*(1+.09*sin(2*t)+.05*sin(t*.56))
    key(flame,t+1,scale=initial*max(.00001,strength))
    key(light,t+1,energy=98*strength)
    key(s.objects['Pool 2'].data,t+1,energy=(40+460*smooth((t-159)/25))*(1-event('extinguish',t)))
    key(s.view_settings,t+1,exposure=-15*event('black',t))
# A cloud of moving wisps, deliberately simple for blocking.
fx=bpy.data.collections.new('08 • Apparition')
s.collection.children.link(fx)
for i in range(28):
    data=bpy.data.meshes.new('Wisp')
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
    bm.to_mesh(data)
    bm.free()
    data.materials.append(bpy.data.materials['Mist'])
    o=bpy.data.objects.new('Wisp',data)
    fx.objects.link(o)
    phase=rng.uniform(0,2*pi)
    start=192+i
    for j in range(17):
        k=j/16
        radius=.49*sin(k*pi)
        theta=phase+4*k
        key(o,start+1+4*j,location=(3.73-1.15*k+radius*cos(theta),11+radius*sin(theta),.47+2.08*k),
            scale=V((.074,.184,.046))*max(.0001,sin(k*pi)))
cams=[]
cursor=0
for n,a,b,title,xyz,aim,mm,*finish in cfg['shots']:
    assert a==cursor and b>a
    cursor=b
    label=f'SH{n:02} {title}'
    cam=bpy.data.objects.new(label,bpy.data.cameras.new(label))
    s.collection.objects.link(cam)
    cam.data.lens=mm
    cam.data.clip_start=.03
    s.timeline_markers.new(label,frame=a+1).camera=cam
    for f,(p,target) in [(a+1,(xyz,aim)),(b,finish or (xyz,aim))]:
        key(cam,f,location=p,rotation_euler=(V(target)-V(p)).to_track_quat('-Z','Y').to_euler())
    cams.append(cam)
assert cursor==s.frame_end
for action in bpy.data.actions:
    for curve in action.fcurves:
        for pt in curve.keyframe_points:pt.interpolation='LINEAR'
s.frame_set(1)
s.camera=cams[0]
s.render.filepath='//frames/'
s.render.engine='BLENDER_WORKBENCH'
s.display.render_aa='FXAA'
s.display.shading.color_type='MATERIAL'
s.display.shading.show_object_outline=False
s.display.shading.show_cavity=False
s.display.shading.cavity_type='WORLD'
s.view_settings.view_transform='Standard'
s.view_settings.look='None'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Spirit_24s.blend'),compress=True)
if '--test' in sys.argv:
    for t in (1,47,53,72,82,127,129,159,179,217,275,301,346,355,367,384):
        s.frame_set(t)
        print('CAM',t,s.camera.name,flush=True)
        s.render.filepath=str(out/f'test{t:03}.png')
        bpy.ops.render.render(write_still=True)
