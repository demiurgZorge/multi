"""Render each stage in a separate scene, keeping the user's camera and rig intact."""
import bmesh
source_scene = S
temporary_stage = None


def world_snapshot(scene):
    actors,props = {},{}
    for ob in scene.objects:
        if "actor_id" in ob or "prop_id" in ob:
            ob=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        if 'actor_id' in ob:
            actors[ob['actor_id']] = dict(position=vec(ob.location), yaw=math.degrees(ob.rotation_euler.z),
                bones={b.name:dict(head=vec(ob.matrix_world@b.head),tail=vec(ob.matrix_world@b.tail)) for b in ob.pose.bones})
        if 'prop_id' in ob:
            props[ob['prop_id']] = dict(position=vec(ob.location),angle=math.degrees(ob.rotation_euler.z))
    return dict(frame=scene.frame_current,actors=actors,props=props)


def discard_preview(scene):
    # Only release generated data. Never purge the user's orphan objects.
    data=[]
    for ob in list(scene.objects):
        if not ob.get('mica_temp') or len(ob.users_scene)>1: continue
        if ob.animation_data and ob.animation_data.action: data.append(ob.animation_data.action)
        if ob.data and ob.data.get('mica_temp'): data.append(ob.data)
        bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.scenes.remove(scene)
    for block in data:
        if not block.users: bpy.data.batch_remove(ids=[block])
    for mat in list(bpy.data.materials):
        if mat.get('mica_temp') and not mat.users:bpy.data.materials.remove(mat)


def leave_stage():
    global S,temporary_stage
    _gait_pending.clear()
    if S!=source_scene:
        bpy.context.window.scene=source_scene
        S=source_scene
    if temporary_stage and temporary_stage.users<=1:
        discard_preview(temporary_stage)
    temporary_stage=None


def preview_stage(doc,candidate):
    global S,temporary_stage,current,plan
    scene=bpy.data.scenes.new('MICA / '+candidate['name'])
    scene['mica_stage']=True
    scene['studio_json']=json.dumps(doc,ensure_ascii=False)
    scene.world=source_scene.world
    scene.frame_end=candidate['end']
    scene.render.fps=candidate['fps']
    scene.render.resolution_x,scene.render.resolution_y=960,540
    scene.render.engine='CYCLES'
    scene.cycles.samples=12
    def link(ob):
        scene.collection.objects.link(ob)
        ob['mica_temp']=True
        return ob
    def new(name,data):
        data['mica_temp']=True
        return link(bpy.data.objects.new(name,data))
    def color(ob,rgb):
        mat=bpy.data.materials.new(ob.name)
        mat['mica_temp']=True
        mat.diffuse_color=(*rgb,1)
        ob.data.materials.append(mat)
    def box(name,dims,rgb,offset=(0,0,0),radius=None):
        mesh=bpy.data.meshes.new(name)
        bm=bmesh.new()
        if radius:
            bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=48,radius1=radius,radius2=radius,depth=1)
        else:bmesh.ops.create_cube(bm,size=1)
        for v in bm.verts:v.co=V(offset)+V([v.co[i]*dims[i] for i in range(3)])
        bm.to_mesh(mesh)
        bm.free()
        ob=new(name,mesh)
        color(ob,rgb)
        mod=ob.modifiers.new('Round','BEVEL')
        mod.width=.012
        mod.segments=3
        return ob
    try:
        bounds=[]
        for key,track in candidate['tracks'].items():
            robot=link(R.copy())
            robot.animation_data_clear()
            robot.name=key
            robot['actor_id']=key
            robot.rotation_mode='XYZ'
            robot['contact_sides']=''.join(sorted({c[2] for c in candidate.get('contacts',[]) if c[1]==key}))
            for piece in R.children:
                copy=link(piece.copy())
                copy.parent=robot
                if piece.get("mica_waiter") or piece.get("mica_cat"):copy.modifiers["MICA"].object=robot
            bounds.extend(row[0] for row in track)
            key_actor(robot,track,candidate['samples'][key])
        def stand(pos):
            h=pos.z-.06
            if h<=.05:return
            base=box('Pedestal',(.17,.17,h),(.13,.24,.32))
            base.location=(pos.x,pos.y,h*.5)
        for event in doc.get('events',[]):
            if event['action']=='place':stand(coords(event['to'],3))
        for key,track in candidate['objects'].items():
            info=doc['props'][key]
            kind=info.get('kind','item')
            if kind=='obstacle':
                ob=box(key,(1,1,1.2),(.11,.34,.43),(0,0,.6),info.get('radius',.25))
            elif kind=='door':
                width=num(info.get('width',.35),.15,2,'width')
                ob=box(key,(width,.04,.65),(.12,.33,.45),(width/2,0,0))
                pivot=track[0][0]
                post=box('Hinge',(.065,.075,pivot.z+.36),(.07,.12,.16))
                post.location=(pivot.x,pivot.y,(pivot.z+.36)*.5)
                stem=box('Stem',(.026,HANDLE_Y,.026),(.16,.21,.24))
                stem.parent=ob
                stem.location=(width,HANDLE_Y/2,0)
                knob=box('Handle',(2*HANDLE_RADIUS,)*3,(.94,.36,.06))
                knob.parent=ob
                knob.location=(width,HANDLE_Y,0)
            else:
                stand(track[0][0])
                ob=box(key,(.12,.12,.12),(.97,.24,.03))
            ob['prop_id']=key
            for f,(pos,angle) in enumerate(track,1):
                bounds.append(pos)
                ob.location=pos
                ob.rotation_euler.z=angle
                ob.keyframe_insert(data_path='location',frame=f)
                ob.keyframe_insert(data_path='rotation_euler',frame=f)
        x,y=[(min(p[i] for p in bounds),max(p[i] for p in bounds)) for i in (0,1)]
        center=V((sum(x)*.5,sum(y)*.5,1.05))
        span=math.hypot(x[1]-x[0],y[1]-y[0])
        floor=box('Ground',(span+200,span+200,.06),(.009,.056,.032))
        floor.location=(center.x,center.y,-.03)
        cam=new('Preview',bpy.data.cameras.new('Preview'))
        scene.camera=cam
        cam.data.type='ORTHO'
        cam.data.ortho_scale=max(4.6,3.6+.95*span)
        cam.location=center+V((7,-3.4,3.3)).normalized()*(span+8)
        if 'gait' in doc:
            center.z=.95
            cam.data.ortho_scale=max(4.1,span+1.55)
            cam.location=center+V((0,-14,1.65))
            for key,track in candidate['tracks'].items():
                label=new('Lane',bpy.data.curves.new('Lane','FONT'))
                label.data.body=key
                label.data.size=.24
                label.data.align_x='CENTER'
                label.location=track[0][0]+V((0,0,1.99))
                label.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
                color(label,(1,.84,.46))
        cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        if 'boxing' in doc:
            boxing_camera(cam,scene,candidate,doc['camera'])
        lamp=new('Softbox',bpy.data.lights.new('Softbox','AREA'))
        lamp.location=center+V((3,-3,5))
        lamp.rotation_euler=(center-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamp.data.energy=900
        lamp.data.size=5
        for a,z,key,text in candidate['lines']:
            label=new('Dialogue',bpy.data.curves.new('Dialogue','FONT'))
            label.data.body=key+' · '+text
            label.data.align_x='CENTER'
            label.data.align_y='CENTER'
            label.data.size=min(.155,4.5/len(label.data.body))
            label.rotation_euler=cam.rotation_euler
            color(label,(1,.86,.45))
            for f in range(scene.frame_end):
                label.location=candidate['tracks'][key][f][0]+V((0,0,2.02))
                label.scale=(float(a<=f<z),)*3
                for prop in ('scale','location'):label.keyframe_insert(data_path=prop,frame=f+1)
            scene.timeline_markers.new(label.data.body,frame=a+1)
    except Exception:
        discard_preview(scene)
        raise
    leave_stage()
    bpy.context.window.scene=scene
    S=temporary_stage=scene
    plan,current=candidate,doc
    S.frame_set(1)
    if 'gait' in doc:
        load_gait_controls(1)
        rotate_lanes(S,None)
    if not bpy.app.background:
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':
                view=area.spaces.active
                view.camera=cam
                view.region_3d.view_perspective='CAMERA'
                view.overlay.show_overlays=False
                view.shading.color_type='MATERIAL'


def key_actor(robot,track,samples):
    last={}
    for f,(pos,yaw,_) in enumerate(track,1):
        robot.location=pos
        robot.rotation_euler=(0,0,yaw)
        robot.keyframe_insert(data_path='location',frame=f)
        robot.keyframe_insert(data_path='rotation_euler',frame=f)
        loc,rot=samples[f-1]
        for b in robot.pose.bones:
            if f==1:
                b.location=(0,0,0)
                b.scale=(1,1,1)
                b.rotation_mode='QUATERNION'
            if b.name=='root':
                b.location=loc
                b.keyframe_insert(data_path='location',frame=f)
            q=rot.get(b.name,I).copy()
            if b.name in last and q.dot(last[b.name])<0:q.negate()
            if f==1 or b.name in rot or b.name in last:
                b.rotation_quaternion=q
                b.keyframe_insert(data_path='rotation_quaternion',frame=f)
            if b.name in rot:last[b.name]=q
            else:last.pop(b.name,None)
    waiter_shoulders(robot,robot.get('contact_sides',''))
