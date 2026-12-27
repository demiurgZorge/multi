from pathlib import Path
import runpy, os, bpy
os.environ['MICA_OFFLINE']='1'
root = Path(__file__).resolve().parents[1]
m = runpy.run_path(str(root/'MICA_Studio.py'))['runtime']
catalog = m['catalog']()['motions']
assert len(catalog)==150, len(catalog)
for k in catalog:
    doc=m['single'](k)
    plan=m['norm'](doc)
    for f in range(plan['end']): m['sample'](plan,f)
    m['timeline'](plan)
print('150 OK')
# In the MICA bind pose the thumbs point inwards. The palm side is +Y
# on both hands. Check actual posed bones in that frame, independent of wrist roll.
m['bake']({'clips':[{'motion':'fist','params':{'side':'both'}}]})
m['S'].frame_set(12)
rig=m['R'].evaluated_get(bpy.context.evaluated_depsgraph_get())
for side in ('.R','.L'):
    hand=rig.pose.bones['hand'+side]
    to_rest=hand.bone.matrix_local @ hand.matrix.inverted()
    for digit in ('index','middle','ring','little','thumb'):
        tip=rig.pose.bones[digit+'.03'+side]
        shift=to_rest @ tip.tail-tip.bone.tail_local
        assert shift.y>.025,(side,digit,shift)
        if digit=='thumb':
            assert shift.x*(1 if side=='.L' else -1)>.04,(side,shift)
print('PASS: bilateral finger flexion and thumb opposition')

for k,doc in m['docs'].items():
    plan=m['norm'](doc)
    print(k,plan['end'],len(plan.get('contacts',[])))
    m['bake'](doc)
    if 'actors' in doc:
        s=m['S']
        actors={x['actor_id']:x for x in s.objects if 'actor_id' in x}
        for f,actor,side,point in plan['contacts']:
            s.frame_set(f+1)
            rig=actors[actor].evaluated_get(bpy.context.evaluated_depsgraph_get())
            if k=='door':
                for digit in ('index','middle','ring','little'):
                    tip=rig.matrix_world@rig.pose.bones[digit+'.03.R'].tail
                    knuckle=rig.matrix_world@rig.pose.bones[digit+'.01.R'].head
                    assert tip.z < knuckle.z-.035,(f,digit,tip,knuckle)
            actual=rig.matrix_world@rig.pose.bones['hand.'+side].tail
            assert (actual-point).length<.001,(k,f,actor,actual,point)
        print('verified',k,m['world_snapshot'](s)['props'])
m['original']()
print('PASS',list(bpy.data.scenes))
assert m['S']==m['source_scene']
assert m['R']['motion_current']=='original'
assert not any(s.get('mica_stage') for s in bpy.data.scenes)
route=m['norm'](m['docs']['route'])
assert all((point-m['V']((0,-1.6,0))).length >= .66999 for point,_,_ in route['tracks']['Mica'])
assert len(route['report']['events'][1]['path'])>2
assert abs(m['norm'](m['docs']['door'])['report']['props']['panel']['angle']-55)<1e-4
assert m['norm'](m['docs']['exchange'])['report']['props']['cube']['end']==[.32,-.61,1.03]
from copy import deepcopy
for bad in ['obstacle','ownership','reach','partner','overlap']:
    d=deepcopy(m['docs']['route' if bad=='obstacle' else 'exchange'])
    if bad=='obstacle': d['props']['column']['at']=[0,0]
    if bad=='ownership': del d['events'][2]
    if bad=='reach': d['props']['cube']['at'][0]=5
    if bad=='partner': d['events'][0]['target']='missing'
    if bad=='overlap': d['events'][3]['start']=3
    try:m['norm'](d)
    except ValueError:continue
    raise AssertionError(bad)
print('PASS: negative scenarios and state restoration')
