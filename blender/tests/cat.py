"""blender -b assets/MICA_01.blend --python-exit-code 1 -P tests/cat.py"""
import bpy,os,runpy
from pathlib import Path

os.environ['MICA_OFFLINE']='1'
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'MICA_Studio.py'))['runtime']
m['set_character']('cat')

def visible_cat(rig):
    meshes=[o for o in rig.children if o.type=='MESH' and not o.hide_render]
    assert len(meshes)==1 and meshes[0].get('mica_cat')
    assert meshes[0].modifiers['MICA'].object==rig
    assert all(g.name in rig.pose.bones for g in meshes[0].vertex_groups)
    return meshes[0]

cat=visible_cat(m['R'])
m['bake'](m['docs']['tabby_walk'])
scene=m['S']
assert scene.frame_end==64
heights=[]
for f in (1,8,14,20,26,32,38,44,50,56,62):
    scene.frame_set(f)
    rig=m['R'].evaluated_get(bpy.context.evaluated_depsgraph_get())
    bones=rig.pose.bones
    heights.append((bones['foot.L'].head.z,bones['foot.R'].head.z,bones['hand.L'].tail.z-bones['upper_arm.L'].head.z))
assert all(max(series)-min(series)>.04 for series in zip(*heights))
assert max(row[2] for row in heights)>0
assert cat.data.shape_keys.key_blocks.get('Tail sway')
m['bake'](m['docs']['boxing'])
actor=next(o for o in m['S'].objects if 'actor_id' in o)
assert visible_cat(actor).data==cat.data
for name in ('waiter','mica','cat'):
    m['set_character'](name)
    assert m['character']()==name
    assert cat.hide_render==(name!='cat')
    if name=='cat':visible_cat(actor)
m['original']()
assert visible_cat(m['R'])==cat
print('PASS cat')
