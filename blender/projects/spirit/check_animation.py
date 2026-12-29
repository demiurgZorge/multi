"""Smoke test the saved animatic in Blender background mode."""
import json
from pathlib import Path
import bpy

s = bpy.context.scene
doc = json.loads((Path(__file__).parent / 'timeline.json').read_text(encoding='utf8'))
assert (s.frame_start, s.frame_end, s.render.fps) == (1, 384, 16)
assert len(s.timeline_markers) == len(doc['shots']) == 10
assert tuple(doc["resolution"]) == (s.render.resolution_x, s.render.resolution_y)
elder, younger, spirit = (s.objects[name] for name in ('elder', 'younger', 'spirit'))
lamp = s.objects['Torch glow']
assert lamp.parent == elder and lamp.parent_bone == 'hand.R'
for n, a, b, *_ in doc['shots']:
    for frame in (a+1, b):
        s.frame_set(frame)
        assert s.camera.name.startswith(f'SH{n:02} '), (frame, s.camera.name)
        assert (elder.location - younger.location).length > .6
        if frame < 241:
            assert spirit.scale.x < .001
        elif frame >= 276:
            assert spirit.scale.x > 1
for frame, lit in [(1, False),(77, True),(352, True),(380, False)]:
    s.frame_set(frame)
    assert (lamp.data.energy > 1) == lit
s.frame_set(1)
p = [obj.location.copy() for obj in (elder, younger)]
s.frame_set(128)
assert all(obj.location.y > start.y + 7 for obj,start in zip((elder,younger),p))
s.frame_set(310)
hand = spirit.pose.bones['hand.R'].tail.copy()
s.frame_set(350)
assert (hand - spirit.pose.bones['hand.R'].tail).length > .2
s.frame_set(384)
assert s.view_settings.exposure < -10
print('Spirit animation OK')
