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
            if not scene.get('mica_stage') and obj.type=='ARMATURE' and obj.pose and required.issubset(obj.pose.bones.keys()):
                candidates.setdefault(obj.as_pointer(),(scene,obj))
    pairs=list(candidates.values())
    if not pairs:
        raise RuntimeError("В этом файле нет скелета с костями MICA. Откройте MICA_01.blend.")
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
