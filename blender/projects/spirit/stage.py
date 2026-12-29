"""Build the encounter from the empty set, using the MICA rest skeleton."""
import json
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector as V, Matrix

BASE = Path(__file__).resolve().parent
OUT = BASE / "output"
if not bpy.app.background:
    raise RuntimeError("Run stage.cmd to avoid replacing the open scene")
bpy.ops.wm.open_mainfile(filepath=str(OUT / "Spirit.blend"))
scene = bpy.context.scene
scene.cycles.samples = 64
cast = json.loads((BASE / "cast.json").read_text(encoding="utf-8-sig"))
actors = {a["id"]: a for a in cast["actors"]}
with bpy.data.libraries.load(str(BASE.parents[1] / "assets/MICA_01.blend")) as (src, dst):
    dst.armatures = ["MICA • FK"]
skeleton = dst.armatures[0]
if not skeleton:
    raise ValueError("Missing MICA FK armature")


def material(name, color, glow=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    if glow:
        m.use_nodes = True
        nodes = m.node_tree.nodes
        em = nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = (*color, 1)
        em.inputs[1].default_value = glow
        m.node_tree.links.new(em.outputs[0], nodes.get("Material Output").inputs[0])
    return m


skin = material("Ochre", (.52,.205,.087))
hair = material("Black", (.025,.014,.012))
cloth = material("Sand", (.68,.43,.21))
leather = material("Leather", (.24,.096,.044))
red = material("Mantle", (.52,.047,.018))
blue = material("Tunic", (.013,.15,.21))
gold = material("Headband", (.97,.49,.056))
mist = material("Mist", (.024,.42,.47), 1.45)
silver = material("Moon", (.49,.97,.94), 1.85)
fire = material("Fire", (1,.26,.016), 6)


def build_actor(a):
    name = a["id"]
    ghost = name == "spirit"
    elder = name == "elder"
    col = bpy.data.collections.new("Cast • "+name)
    scene.collection.children.link(col)
    rig = bpy.data.objects.new(name, skeleton.copy())
    col.objects.link(rig)
    rig.show_in_front = False
    rig.data.display_type = 'STICK'
    rig["reference"] = "refs/"+name+".png"
    bones = rig.data.bones
    bpy.context.view_layer.update()

    def shape(bone, pos, size, mat, rotation=None, tag="body", taper=None):
        data = bpy.data.meshes.new(name+"."+tag+"."+bone)
        bm = bmesh.new()
        if taper is None:
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1)
        else:
            bmesh.ops.create_cone(bm, segments=16, radius1=1, radius2=taper, depth=2, cap_ends=True)
        bm.to_mesh(data)
        bm.free()
        o = bpy.data.objects.new(data.name, data)
        col.objects.link(o)
        o.data.materials.append(mat)
        o.parent = rig
        o.parent_type = "BONE"
        o.parent_bone = bone
        rest = bones[bone]
        parent = rest.matrix_local @ Matrix.Translation((0,rest.length,0))
        o.matrix_parent_inverse = parent.inverted()
        o.location = pos
        if rotation:
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = rotation
        o.scale = size
        return o

    def segment(bone, radius, mat):
        b = bones[bone]
        vec = b.tail_local-b.head_local
        shape(bone, (b.head_local+b.tail_local)/2, (radius,radius,vec.length*.61),
              mat,vec.to_track_quat('Z','Y'))

    robe = mist if ghost else red if elder else blue
    face = silver if ghost else skin
    shape("chest",(0,0,1.27),(.238,.145,.238),robe)
    shape("spine",(0,0,1.065),(.191,.132,.221),mist if ghost else cloth if elder else blue)
    shape("pelvis",(0,0,.926),(.22,.157,.136),robe,taper=.8)
    shape("spine",(0,0,1.02),(.19,.141,.034),silver if ghost else leather,taper=1)
    segment("neck",.074,face)
    shape("head",(0,-.035,1.64),(.106,.112,.145),face)
    shape("head",(0,-.142,1.63),(.022,.026,.038),face)
    shape("head",(0,.015,1.714),(.119,.134,.108),silver if ghost else hair)
    shape("head",(0,.089,1.56 if elder else 1.63),(.11,.075,.25 if elder or ghost else .13),silver if ghost else hair)
    if not elder and not ghost:
        shape("head",(0,-.006,1.7),(.12,.147,.024),gold,taper=1)
    if ghost:
        shape("pelvis",(0,0,.55),(.32,.225,.395),mist,taper=.61)
        for i in range(4):
            shape("pelvis",(0,0,.14-i*.049),(.28-i*.05,.16,.032),mist)
    for side,k in [(".L",1),(".R",-1)]:
        shape("head",(k*.045,-.136,1.662),(.014,.012,.008),mist if ghost else hair)
        segment("upper_arm"+side,.072,robe if elder or ghost else skin)
        segment("forearm"+side,.057,face)
        segment("hand"+side,.054,face)
        if not ghost:
            segment("thigh"+side,.099,leather)
            segment("shin"+side,.071,cloth)
            shape("foot"+side,(.16*k,-.071,.067),(.077,.151,.067),leather)
    if a.get("torch"):
        bone = a["torch"]
        grip = bones[bone].tail_local.copy()
        grip.z += .04
        # Torch is vertical in the posed grip. Transform shaft back to bind space.
        rig["has_torch"] = True

    def aim(bone, direction):
        p = rig.pose.bones[bone]
        bpy.context.view_layer.update()
        m = p.matrix.copy()
        q = (m.to_3x3() @ V((0,1,0))).rotation_difference(V(direction).normalized())
        p.matrix = Matrix.LocRotScale(m.translation,q @ m.to_quaternion(),None)

    for side,k in [(".L",1),(".R",-1)]:
        aim("upper_arm"+side,(.17*k,-.12,-1))
        aim("forearm"+side,(-.08*k,-.24,-1))
    if a["gesture"] == "hold":
        aim("upper_arm.R",(-.6,-.5,-1))
        aim("forearm.R",(-.23,-1,.97))
        aim("hand.R",(0,-1,.25))
    elif a["gesture"] == "offer":
        aim("upper_arm.R",(-.25,-1,-.7))
        aim("forearm.R",(.16,-1,.22))
        aim("hand.R",(0,-1,.3))
    elif a["gesture"] != "rest":
        raise ValueError(a["gesture"])
    bpy.context.view_layer.update()
    if a.get("torch"):
        q = (rig.pose.bones[bone].matrix @ bones[bone].matrix_local.inverted()).to_quaternion().inverted()
        def torch(h, size, mat, taper):
            return shape(bone,grip+q @ V((0,0,h)),size,mat,q,"torch",taper)
        torch(.145,(.019,.019,.305),leather,1.3)
        torch(.425,(.046,.046,.098),hair,1.35)
        torch(.63,(.066,.066,.135),fire,.04)
        lamp = bpy.data.lights.new("Torch glow","POINT")
        lamp.energy = 62
        lamp.color = (1,.36,.065)
        lamp.shadow_soft_size = .23
        light = bpy.data.objects.new("Torch glow",lamp)
        col.objects.link(light)
        light.parent = rig
        light.parent_type = "BONE"
        light.parent_bone = bone
        light.matrix_parent_inverse = (bones[bone].matrix_local @ Matrix.Translation((0,bones[bone].length,0))).inverted()
        light.location = grip+q @ V((0,0,.71))
    rig.location = a["xyz"]
    delta = V(actors[a["target"]]["xyz"])-rig.location
    delta.z = 0
    rig.rotation_euler = delta.to_track_quat('-Y','Z').to_euler()
    rig.scale = (a["height"]/1.82,)*3
    return rig


rigs = [build_actor(a) for a in actors.values()]
cams = []
for spec in cast["cameras"]:
    cam = bpy.data.objects.new(spec["id"],bpy.data.cameras.new(spec["id"]))
    scene.collection.objects.link(cam)
    cam.location = spec["xyz"]
    cam.rotation_euler = (V(spec["aim"])-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.lens = spec["mm"]
    cams.append(cam)
scene.camera = cams[0]
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active = rigs[0]
bpy.context.view_layer.update()
assert len(rigs)==3 and len(cams)==2
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "Encounter.blend"),compress=True)
if "--preview" in sys.argv:
    for cam in cams:
        scene.camera = cam
        scene.render.filepath = str(OUT / (cam.name+".png"))
        bpy.ops.render.render(write_still=True)
