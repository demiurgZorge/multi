from pathlib import Path
import bpy,runpy,os,math
from bpy_extras.object_utils import world_to_camera_view
os.environ['MICA_OFFLINE']='1'
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'MICA_Studio.py'))['runtime']
m['bake'](m['docs']['boxing'])
scene=m['S']
assert scene.frame_end==320 and scene.render.fps==16
actor=next(o for o in scene.objects if o.get('actor_id')=='Boxer')
margin=1
last={}
max_step=0
beats=m['docs']['boxing']['boxing']
impacts={40*i+t+1:k for i,b in enumerate(beats) for t,k in b['hits']}
assert len(impacts)==21
orbit=0
wrists={}
max_turn=0
for f in range(1,321):
    scene.frame_set(f)
    deps=bpy.context.evaluated_depsgraph_get()
    rig=actor.evaluated_get(deps)
    cam=scene.camera.evaluated_get(deps)
    if f%40==1: start_x=rig.matrix_world.translation.x
    if f%40==0:
        assert abs(rig.matrix_world.translation.x-start_x-beats[f//40-1]['move'][0])<.001
    if f in impacts:
        kind=impacts[f]
        suffix='.L' if kind=='jab' or kind.endswith('_L') else '.R'
        assert rig.pose.bones['hand'+suffix].tail.y < (-.75 if kind in ('jab','cross') else -.51), (f,kind)
    for j,side in m['sides']:
        bones=rig.pose.bones
        hand=bones['hand'+side]
        across=j*(bones['little.01'+side].head-bones['index.01'+side].head)
        palm=across.cross(hand.vector).normalized()
        assert hand.vector.normalized().dot(bones['forearm'+side].vector.normalized())>.999
        if f%40==1:
            assert palm.y>.44 and j*palm.x<-.48,(side,f,palm)
        if f in impacts and side==suffix and kind in ('jab','cross'):
            assert palm.z<-.82,(side,f,palm)
        if f>1:max_turn=max(max_turn,wrists[side].angle(palm))
        wrists[side]=palm
    forward=cam.matrix_world.to_3x3().col[2]
    angle=math.atan2(forward.x,-forward.y)
    if f>1:
        step=(angle-prev)%(2*math.pi)
        assert 0<step<.03
        orbit+=step
    prev=angle
    for bone in rig.pose.bones:
        point=rig.matrix_world@bone.tail
        x,y,z=world_to_camera_view(scene,cam,point)
        assert z>0
        margin=min(margin,x,y,1-x,1-y)
        if bone.name in last:max_step=max(max_step,(point-last[bone.name]).length)
        last[bone.name]=point
    if f in (11,19,56,64,91,145,165,190,232,255,303,320):
        print(f,rig.pose.bones['hand.L'].tail,rig.pose.bones['hand.R'].tail,flush=True)
        if os.getenv('BOXING_PREVIEW'):
            scene.render.resolution_percentage=40
            scene.cycles.samples=2
            scene.cycles.use_denoising=False
            scene.render.filepath=f'/tmp/box{f:03d}.png'
            bpy.ops.render.render(write_still=True,scene=scene.name)
print('minimum margin',margin,'max travel',max_step)
print('max wrist turn',math.degrees(max_turn))
assert max_turn<math.radians(60)
assert margin>.035 and max_step<.4 and abs(orbit-2*math.pi)<.001
