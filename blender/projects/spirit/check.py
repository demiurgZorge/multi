"""Run with blender -b output/Encounter.blend --python-exit-code 1 -P check.py."""
from pathlib import Path
import json
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

root = Path(__file__).resolve().parent
scene = bpy.context.scene
objects = scene.objects
cast = json.loads((root / "cast.json").read_text(encoding="utf-8"))
refs = json.loads((root / "refs.json").read_text(encoding="utf-8"))
assert all((root / path).is_file() for path in refs.values())
bpy.context.view_layer.update()
assert len({objects[a["id"]].data.name for a in cast["actors"]}) == 3
for actor in cast["actors"]:
    rig = objects[actor["id"]]
    assert rig.type == "ARMATURE" and rig.data.library is None
    assert (rig.location - Vector(actor["xyz"])).length < .001
    assert rig["reference"] == refs[actor["id"]]
    head = rig.matrix_world @ rig.pose.bones["head"].head
    uv = world_to_camera_view(scene, scene.camera, head)
    assert uv.z > 0 and 0 < uv.x < 1 and 0 < uv.y < 1, actor["id"]
    if actor.get("torch"):
        lamp = objects["Torch glow"]
        assert lamp.parent == rig and lamp.parent_bone == actor["torch"]
        grip = rig.matrix_world @ rig.pose.bones[actor["torch"]].tail
        assert .5 < (lamp.matrix_world.translation - grip).length < .9
for camera in cast["cameras"]:
    assert objects[camera["id"]].type == "CAMERA"
print("Spirit scene OK")
