from pathlib import Path
import bpy,os,runpy,time
os.environ['MICA_OFFLINE']='1'
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'MICA_Studio.py'))['runtime']
t=time.monotonic()
m['start_gait'](5)
print('built',time.monotonic()-t,flush=True)
s=m['S']
s.frame_set(38)
actors={o['actor_id']:o for o in s.objects if 'actor_id' in o}
before=actors['1'].animation_data.action
s.gait_lane=2
s.gait_swing=33
t=time.monotonic()
m['flush_gait']()
print('changed',time.monotonic()-t)
assert m['current']['gait'][1]['params']['swing']==33

assert actors['1'].animation_data.action==before and s.frame_current==38
s.gait_angle=90
assert abs(actors['1'].delta_rotation_euler.z-1.570796)<.00001
s.gait_other='tired'
s.gait_mix=.5
m['flush_gait']()
assert m['plan']['report']['profiles']['2']['values']['swing']==11.5
assert len(m['GAIT_FIELDS'])==24
for k in m['GAIT_STYLES']:
    _,p=m['gait_config'](dict(style=k))
    first,r=m['gait_pose'](p,0)
    last,q=m['gait_pose'](p,1)
    assert (first-last).length<1e-5
    assert all(abs(q[n].normalized().dot(r[n].normalized()))>.99999 for n in q),(k,[(n,q[n].normalized().dot(r[n].normalized()),q[n].magnitude) for n in q if abs(q[n].normalized().dot(r[n].normalized()))<=.99999])
    # Evaluate actual foot contact in the treadmill frame.
    m['set_lane'](1,dict(style=k))
    s.gait_angle=0
    for frame in range(1,20):
        u=2*p['cycles']*(frame-1)/160
        if (u+.01*p['support'])%2 >= .02*p['support']:continue
        s.frame_set(frame)
        rig=actors['1'].evaluated_get(bpy.context.evaluated_depsgraph_get())
        foot=rig.pose.bones['foot.L']
        diff=foot.head-foot.bone.head_local
        expected=((u+.01*p['support'])%2-.01*p['support'])*p['stride']*.01
        assert abs(diff.y-expected)<.001 and abs(diff.z)<.001,(k,frame,diff)
for count in (1,8):
    m['start_gait'](count)
    assert len(m['plan']['tracks'])==count
m['original']()
print('PASS gait')
