"""Non-destructive shot controls for the active MICA scene."""
def whole(value, lo, hi, label):
    if type(value) is not int:
        raise ValueError(label+' must be an integer')
    return num(value, lo, hi, label)


def scene_frame(value):
    return whole(value, S.frame_start, S.frame_end, 'frame')


def describe_camera():
    if not S.camera:
        return {}
    cam = S.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return dict(name=cam.name, position=vec(cam.matrix_world.translation),
                direction=vec(cam.matrix_world.to_quaternion()@V((0,0,-1))),
                type=cam.data.type, lens=cam.data.lens, scale=cam.data.ortho_scale,
                animated=bool(cam.animation_data), frame=S.frame_current)


def camera_pose(desc):
    position = coords(desc.get('position'),3)
    delta = coords(desc.get('target'),3)-position
    if delta.length < .001:
        raise ValueError('Camera and target coincide')
    return position, delta.to_track_quat('-Z','Y')


def update_camera(body):
    check(body,'position target type scale lens keys reset')
    old = S.camera
    if not old:
        raise ValueError('Scene has no camera')
    owned = old.get('mica_original_camera')
    if body.get('reset') is True:
        if not owned:
            return describe_camera()
        new = S.objects.get(owned)
        if not new:
            raise ValueError('Original camera missing')
    else:
        mode = body.get('type',old.data.type)
        if mode not in ('PERSP','ORTHO'):
            raise ValueError('Use PERSP or ORTHO')
        lens = num(body.get('lens',old.data.lens),1,500,'lens')
        scale = num(body.get('scale',old.data.ortho_scale),.02,300,'scale')
        keys = body.get('keys')
        poses = []
        if keys is not None:
            if not isinstance(keys,list) or not 2<=len(keys)<=120 or set(body)&{'position','target'}:
                raise ValueError('Supply 2..120 keys instead of a static pose')
            for key in keys:
                check(key,'frame position target')
                frame = scene_frame(key.get('frame'))
                if poses and frame<=poses[-1][0]:
                    raise ValueError('Camera frames must increase')
                poses.append((frame,*camera_pose(key)))
        elif 'position' in body or 'target' in body:
            poses.append((None,*camera_pose(body)))
        else:
            poses.append((None,old.matrix_world.translation.copy(),old.matrix_world.to_quaternion()))
        data = old.data.copy()
        data.animation_data_clear()
        data.type, data.lens, data.ortho_scale = mode,lens,scale
        new = bpy.data.objects.new('MICA Shot',data)
        new['mica_original_camera'] = owned or old.name
        data['mica_temp'] = new['mica_temp'] = True
        S.collection.objects.link(new)
        new.rotation_mode='QUATERNION'
        previous=None
        for frame,pos,q in poses:
            if previous and previous.dot(q)<0:q.negate()
            previous=q
            new.location,new.rotation_quaternion=pos,q
            if frame is not None:
                for prop in ('location','rotation_quaternion'):
                    new.keyframe_insert(data_path=prop,frame=frame)
    S.camera=new
    for obj in S.objects:
        if obj.type=='FONT' and obj.get('mica_temp'):
            face=obj.constraints.get('MICA Facing')
            if not face:
                face=obj.constraints.new('COPY_ROTATION')
                face.name='MICA Facing'
            face.target=new
    if bpy.context.screen:
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D' and area.spaces.active.camera==old:
                area.spaces.active.camera=new
    if owned:
        data=old.data
        action=old.animation_data.action if old.animation_data else None
        bpy.data.objects.remove(old,do_unlink=True)
        if not data.users:bpy.data.cameras.remove(data)
        if action and not action.users:bpy.data.actions.remove(action)
    S.frame_set(S.frame_current)
    return describe_camera()


def describe_lights():
    return [dict(name=o.name,type=o.data.type,position=vec(o.matrix_world.translation),
                 direction=vec(o.matrix_world.to_quaternion()@V((0,0,-1))),
                 energy=o.data.energy,color=vec(o.data.color),size=getattr(o.data,'size',None),
                 enabled=not o.hide_render,managed=bool(o.get('mica_lamp')))
            for o in S.objects if o.type=='LIGHT']


def update_lights(body):
    check(body,'name type position target energy color size enabled reset')
    if body.get('reset') is True:
        for ob in list(S.objects):
            if ob.type!='LIGHT':continue
            if ob.get('mica_lamp'):
                data=ob.data
                bpy.data.objects.remove(ob,do_unlink=True)
                if not data.users:bpy.data.lights.remove(data)
            elif 'mica_saved_light' in ob:
                original=json.loads(ob['mica_saved_light'])
                ob.location,ob.rotation_euler=original['loc'],original['rot']
                ob.data.energy,ob.data.color=original['power'],original['rgb']
                if ob.data.type=='AREA':ob.data.size=original['size']
                ob.hide_render,ob.hide_viewport=original['hidden']
                del ob['mica_saved_light']
        bpy.context.view_layer.update()
        return describe_lights()
    name=body.get('name')
    if not isinstance(name,str) or not name.strip() or len(name.encode())>60 or '\x00' in name:
        raise ValueError('Expected light name (1..60 bytes)')
    ob=S.objects.get(name)
    if ob and (ob.type!='LIGHT' or ob.parent or ob.data.users>1 or len(ob.users_scene)>1):
        raise ValueError('Expected an independent scene light')
    kind=body.get('type',ob.data.type if ob else 'AREA')
    if kind not in ('AREA','POINT','SUN') or (ob and ob.data.type!=kind):
        raise ValueError('Create a new name to change type. Use AREA, POINT or SUN')
    if kind!='AREA' and 'size' in body:raise ValueError('size requires AREA')
    power=num(body.get('energy',ob.data.energy if ob else (2 if kind=='SUN' else 400)),0,100000,'energy')
    size=num(body.get('size',getattr(ob.data,'size',2) if ob else 2),.01,100,'size')
    color=coords(body.get('color',list(ob.data.color) if ob else [1,1,1]),3)
    if min(color)<0 or max(color)>1:raise ValueError('RGB 0..1')
    enabled=body.get('enabled',not ob.hide_render if ob else True)
    if type(enabled)!=bool:raise ValueError('enabled must be boolean')
    pos=coords(body.get('position',list(ob.location) if ob else [2,-3,4]),3)
    rot=None
    if 'target' in body or not ob:
        rot=camera_pose(dict(position=list(pos),target=body.get('target',[0,0,1])))[1].to_euler() if kind!='POINT' else None
    if not ob:
        if bpy.data.objects.get(name) or len(describe_lights())>=20:
            raise ValueError('Name in use or too many lights')
        ob=bpy.data.objects.new(name,bpy.data.lights.new(name,kind))
        ob['mica_lamp']=ob['mica_temp']=ob.data['mica_temp']=True
        S.collection.objects.link(ob)
    elif not ob.get('mica_lamp') and 'mica_saved_light' not in ob:
        ob['mica_saved_light']=json.dumps(dict(loc=list(ob.location),rot=list(ob.rotation_euler),
            power=ob.data.energy,rgb=list(ob.data.color),size=getattr(ob.data,'size',None),
            hidden=[ob.hide_render,ob.hide_viewport]))
    ob.location=pos
    if rot is not None:ob.rotation_euler=rot
    ob.data.energy,ob.data.color=power,color
    if kind=='AREA':ob.data.size=size
    ob.hide_render=ob.hide_viewport=not enabled
    bpy.context.view_layer.update()
    return describe_lights()
