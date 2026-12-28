def assign(action):
    A.action=action
    if bpy.app.version >= (4,4,0):
        if not len(action.slots):action.slots.new('OBJECT',R.name)
        A.action_slot=action.slots[0]
def reset():
    for b in P:
        b.rotation_mode='QUATERNION'
        b.rotation_quaternion=I;b.location=(0,0,0);b.scale=(1,1,1)
    waiter_shoulders(R)
def original():
    leave_stage()
    action=bpy.data.actions.get(R.get('mica_original',''))
    if not action:raise ValueError('Original action unavailable')
    assign(action);reset()
    a,b,rate,base=R['mica_range']
    S.frame_start=int(a);S.frame_end=int(b);S.render.fps=int(rate);S.render.fps_base=base
    S.frame_set(int(a));R['motion_current']='original'
def bake(doc,start=1):
    global current,plan
    candidate=norm(doc)
    if "report" in candidate:return preview_stage(doc,candidate)
    leave_stage()
    prev=A.action
    old=(S.frame_start,S.frame_end,S.frame_current,S.render.fps,S.render.fps_base,S.use_preview_range)
    action=bpy.data.actions.new('Studio / '+candidate['name'])
    try:
        assign(action);reset()
        action['mica_generated']='studio1'
        action['studio_json']=json.dumps(doc,ensure_ascii=False)
        frames=candidate['end'];last={}
        active=set(pose('idle',0,{})[1])
        for c in candidate['clips']:
            if not c['base']:active.update(overlay(c['motion'],c['params'],.5))
        for f in range(frames):
            loc,rot=sample(candidate,f)
            P['root'].location=loc
            P['root'].keyframe_insert(data_path='location',frame=f+1,group='root')
            for name in (P.keys() if f==0 else active):
                q=rot.get(name,I).copy()
                if name in last and last[name].dot(q)<0:q.negate()
                last[name]=q
                b=P[name];b.rotation_quaternion=q
                b.keyframe_insert(data_path='rotation_quaternion',frame=f+1,group=name)
        S.frame_start=1;S.frame_end=frames;S.use_preview_range=False
        S.render.fps=candidate['fps'];S.render.fps_base=1
        S.frame_set(min(start,frames))
        R['motion_current']=candidate['name']
        plan=candidate;current=doc
    except Exception:
        A.action=prev
        S.frame_start,S.frame_end,frame,S.render.fps,S.render.fps_base,S.use_preview_range=old
        S.frame_set(frame);bpy.data.actions.remove(action)
        raise
    # Preserve earlier actions. Only release unused temporary bakes from this session.
    if prev and prev.get('mica_generated')=='studio1' and prev.users==0 and prev.name in temporary:
        temporary.discard(prev.name);bpy.data.actions.remove(prev)
    temporary.add(action.name)
temporary=set()
def stop_preview():
    api=bpy.app.driver_namespace.get('_mica_api')
    if api:api.playing=False
    if not bpy.app.background and bpy.context.screen and bpy.context.screen.is_animation_playing:
        bpy.ops.screen.animation_cancel(restore_frame=False)
def single(name):return {'name':name,'clips':[{'motion':name}]}
def append_clip(c):
    if S!=source_scene:raise ValueError('Edit actor clips in stage JSON')
    if R.get('motion_current')=='original':raise ValueError('Select Studio animation first')
    t=S.frame_current
    event={'start':(t-1)/plan['fps'],**c}
    return {**current,'clips':current['clips']+[event]}
