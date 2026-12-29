"""Validate Spirit's master script, optionally regenerate the legacy Blender inputs."""
import argparse
import json
from pathlib import Path
import sys
import struct

ROOT = Path(__file__).resolve().parent
MASTER = ROOT / 'shots_en_16fps.json'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def export(doc):
    refs = {key: value['file'] for key, value in doc['assets'].items()}
    block = doc['blocking']
    for path in [*refs.values(), *block['build_order'], block['preview'], block['blend']]:
        require((ROOT / path).is_file(), f'Missing input {path}')
    require(doc['frames'] == doc['fps'] * doc['seconds'] == 384, 'Duration')
    require(doc['fps'] == 16 and doc['resolution'] == [512, 288], 'Render settings')
    timeline = {k: doc[k] for k in ('fps', 'frames', 'resolution')}
    timeline.update(walks=block['walks'], events=block['events'], shots=[])
    require(block['cut_to_cast_frame'] == 160 and block['walk_offsets_xy'] ==
            {'elder':[.08, 0], 'younger':[-.51, -.41]}, 'Update animate.py for new staging')
    for interval in list(block['events'].values()) + [w['range'] for w in block['walks']]:
        require(0 <= interval[0] < interval[1] < doc['frames'], str(interval))
    cursor = 0
    for i, shot in enumerate(doc['shots'], 1):
        sid, a, b = shot['id'], shot['in'], shot['out']
        require(sid == f'SH{i:02}' and a == cursor < b, f'{sid} cut')
        require(shot['frames'] == b-a == doc['fps']*shot['seconds'], sid)
        cursor = b
        require(shot['scene'] in doc['scenes'] and set(shot['refs']) <= refs.keys(), sid+' refs')
        keys = shot['keyframes']
        frames = [k['frame'] for k in keys]
        require(frames == sorted(set(frames)) and frames[0] == a and frames[-1] == b-1, sid+' beats')
        require(all(shot[k].strip() for k in ('action_ru','direction_ru','image_prompt','motion_prompt','qc_ru')), sid)
        cam = shot['camera']
        poses = cam['poses']
        require([p['frame'] for p in poses] == ([a] if cam['move']=='static' else [a,b-1]), sid+' camera')
        row = [i, a, b, shot['title_ru'], poses[0]['xyz'], poses[0]['aim'], cam['lens_mm']]
        if len(poses)==2:
            row.extend((poses[1]['xyz'], poses[1]['aim']))
        timeline['shots'].append(row)
        p = shot['production']
        route = p['pipeline']
        require(route in ('neural','blender','blender_guided_neural'), sid+' route')
        require(('blender' in p) == (route!='neural'), sid+' Blender inputs')
        require(('neural' in p) == ('anchor' in shot) == (route!='blender'), sid+' RGB inputs')
        if 'blender' in p:
            bl = p['blender']
            require((bl['frame_start'], bl['frame_end']) == (a+1,b), sid+' range')
            require(bl['camera']==sid+' '+shot['title_ru'] and bl['source']==block['blend'], sid+' scene')
            require(bl['output']==('rgb' if route=='blender' else 'depth'), sid+' pass')
            if bl['form']=='A':
                for track in bl['tracks']:
                    value=doc
                    for token in track.split('.'):
                        value=value[int(token)] if isinstance(value,list) else value[token]
            else:
                require(bl['form']=='B' and bl['script']=='animate.py' and
                        set(bl['effects']) <= block['events'].keys(), sid+' script')
        if 'neural' in p:
            require(shot['anchor']['file']==p['neural']['start_image']=='frames/'+keys[0]['id']+'.png', sid+' anchor')
            require(shot['anchor']['frame']==a, sid+' start')
            if shot['anchor']['status'] == 'generated':
                with (ROOT / shot['anchor']['file']).open('rb') as image:
                    header = image.read(26)
                require(header[:8] == b'\x89PNG\r\n\x1a\n' and len(header) == 26
                        and struct.unpack('>IIBB', header[16:26]) == (*doc['resolution'], 8, 2),
                        sid+' expected RGB PNG at project resolution')
            if route=='blender_guided_neural':
                require(p['neural']['control']==p['blender']['sequence'], sid+' depth')
    require(cursor == doc['frames'] and len(doc['shots'])==10, 'Incomplete edit')
    return {'refs': refs, 'space': doc['world']['space'], 'cast': doc['world']['cast'], 'timeline': timeline}


def check_blend(doc):
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    require((scene.frame_start,scene.frame_end,scene.render.fps)==(1,doc['frames'],doc['fps']), 'Scene timing')
    for shot in doc['shots']:
        for pose in shot['camera']['poses']:
            scene.frame_set(pose['frame']+1)
            camera = scene.camera
            require(camera.name==shot['id']+' '+shot['title_ru'], camera.name)
            require(abs(camera.data.lens-shot['camera']['lens_mm'])<.001, camera.name+' lens')
            require((camera.location-Vector(pose['xyz'])).length<.001, camera.name+' location')
            forward=camera.matrix_world.to_quaternion() @ Vector((0,0,-1))
            require(forward.dot((Vector(pose['aim'])-camera.location).normalized())>.99999, camera.name+' aim')
    print('All camera keys match the saved scene')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true',help='Regenerate the four Blender input files')
    blender='bpy' in sys.modules
    args=parser.parse_args([] if blender else None)
    doc=load(MASTER)
    for name,data in export(doc).items():
        path=ROOT/(name+'.json')
        if not path.exists() or load(path) != data:
            require(args.write, f'{name}.json differs from master')
            path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if blender:
        check_blend(doc)
    print('Spirit OK: 10 shots, 384 frames, 4 matching inputs')
