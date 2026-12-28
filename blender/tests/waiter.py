"""blender -b assets/MICA_01.blend --python-exit-code 1 -P tests/waiter.py"""
from pathlib import Path
import bpy,os,runpy
os.environ['MICA_OFFLINE']='1'
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'MICA_Studio.py'))['runtime']
rig=m['R']
old={o.name:(o.hide_render,o.hide_viewport) for o in rig.children}
m['set_character']('waiter')
def skin(r):
    visible=[o for o in r.children if o.type=='MESH' and not o.hide_render]
    assert len(visible)==1 and visible[0].get('mica_waiter')
    assert visible[0].modifiers['MICA'].object==r
    return visible[0]
mesh=skin(rig).data
assert m['S'].world.get('mica_green')
for name in m['catalog']()['motions']:
    m['bake'](m['single'](name))
    m['S'].frame_set(max(1,m['S'].frame_end//2))
    obj=skin(rig).evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert all(abs(x)<50 for corner in obj.bound_box for x in corner),name
print('150 waiter actions OK',flush=True)
for name in ('boxing','door','exchange','greeting','duet'):
    m['bake'](m['docs'][name])
    s=m['S']
    actors={o['actor_id']:o for o in s.objects if 'actor_id' in o}
    for r in actors.values():assert skin(r).data==mesh
    for f,key,side,target in m['plan'].get('contacts',[]):
        s.frame_set(f+1)
        r=actors[key].evaluated_get(bpy.context.evaluated_depsgraph_get())
        assert (r.matrix_world@r.pose.bones['hand.'+side].tail-target).length<.001
    m['set_character']('mica')
    assert all((o.hide_render,o.hide_viewport)==old[o.name] for o in rig.children if o.name in old)
    m['set_character']('waiter')
    for r in actors.values():skin(r)
m['original']()
m['set_character']('mica')
assert len([o for o in rig.children if o.get('mica_waiter')])==1
print('PASS waiter')
