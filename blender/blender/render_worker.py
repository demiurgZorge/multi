"""Run only in the isolated background Blender process."""
import bpy
import json
import sys
import runpy
from pathlib import Path

folder=Path(sys.argv[-1])
job=json.loads((folder/'job.json').read_text(encoding='utf8'))
scene=bpy.data.scenes[job['scene']]
bpy.context.window.scene=scene
render=scene.render
render.engine='CYCLES'
select_device=runpy.run_path(str(Path(__file__).with_name('cycles_device.py')))['select_device']
selected=select_device(scene,bpy.context.preferences.addons['cycles'].preferences,job['requested_device'])
temp=folder/'device.tmp'
temp.write_text(json.dumps(selected),encoding='utf8')
temp.replace(folder/'device.json')
scene.cycles.samples=job['samples']
scene.cycles.use_denoising=False
# Preserve the source portrait framing when exporting stock MICA to landscape.
camera=scene.camera
if camera.data.type=='ORTHO' and not camera.get('mica_original_camera'):
    old_aspect=render.resolution_x/render.resolution_y
    aspect=job['width']/job['height']
    camera.data.ortho_scale*=max(1, max(1,aspect)/max(1,old_aspect),
                                   max(1,1/aspect)/max(1,1/old_aspect))
render.resolution_x,render.resolution_y=job['width'],job['height']
render.resolution_percentage=100
render.use_border=False
render.use_sequencer=False
render.use_compositing=False
render.use_file_extension=True
for switch in ('use_file_output','use_save_output'):
    if hasattr(render,switch):setattr(render,switch,True)
scene.frame_start,scene.frame_end=job['start'],job['end']
scene.frame_step=1
scene.frame_set(job['start'])
fmt=render.image_settings
video=job['kind']=='render'
if hasattr(fmt,'media_type'):
    fmt.media_type='VIDEO' if video else 'IMAGE'
if video:
    if not hasattr(fmt,'media_type'):fmt.file_format='FFMPEG'
    render.ffmpeg.format='MPEG4'
    render.ffmpeg.codec='H264'
    render.ffmpeg.constant_rate_factor='HIGH'
    render.ffmpeg.audio_codec='NONE'
    if hasattr(render.ffmpeg,'use_autosplit'):render.ffmpeg.use_autosplit=False
    render.filepath=str(folder/'movie')
else:
    fmt.file_format='PNG'
    render.filepath=str(folder/'frame.png')
fmt.color_mode='RGB'


def progress(scene,*args):
    (folder/'progress').write_text(str(scene.frame_current),encoding='ascii')


bpy.app.handlers.render_write.append(progress)
result=bpy.ops.render.render(animation=video,write_still=not video,scene=scene.name)
outputs=list(folder.glob('movie*.mp4' if video else 'frame.png'))
if 'FINISHED' not in result or len(outputs)!=1 or not outputs[0].stat().st_size:
    raise RuntimeError('No complete render output')
outputs[0].rename(folder/('done.mp4' if video else 'done.png'))
