"""Per-lane edits. Only rebuild the selected action after a short slider pause."""
_gait_loading=False
_gait_pending={}
_gait_deadline=0


def in_lab():
    return S!=source_scene and 'gait' in current


def start_gait(count):
    whole(count,1,8,'count')
    rows=[dict(style=k) for k in list(GAIT_STYLES)[:count]]
    if in_lab():
        flush_gait()
        for i,row in enumerate(current['gait'][:count]):rows[i]=row
    angle=S.gait_angle if in_lab() else 25
    stop_preview()
    bake(dict(version=3,name='gait',gait=rows,angle=angle))


def rotate_lanes(scene,context):
    if _gait_loading or scene!=S or not in_lab():return
    current['angle']=S.gait_angle
    for ob in S.objects:
        if 'actor_id' in ob:ob.delta_rotation_euler.z=radians(S.gait_angle)
    S['studio_json']=json.dumps(current)



def set_lane(index,patch):
    if not in_lab():raise ValueError('Launch gait first')
    whole(index,1,len(current['gait']),'lane')
    check(patch,'style other mix params')
    key=str(index)
    old=current['gait'][index-1]
    row={**old,**patch}
    if set(patch)&{'style','other','mix'}:
        row['params']=patch.get('params',{})
    elif 'params' in patch:
        row['params']={**old.get('params',{}),**patch['params']}
    config,values=gait_config(row)
    samples=[gait_pose(values,f/160) for f in range(160)]
    actor=next(o for o in S.objects if o.get('actor_id')==key)
    action=actor.animation_data.action
    actor.animation_data.action=None
    try:
        key_actor(actor,plan['tracks'][key],samples)
    except Exception:
        actor.animation_data.action=action
        raise
    if action and not action.users:bpy.data.actions.remove(action)
    plan['samples'][key]=samples
    current['gait'][index-1]=config
    result=dict(**config,values=values)
    plan['report']['profiles'][key]=result
    S['studio_json']=json.dumps(current)
    S.frame_set(S.frame_current)
    return result


def flush_gait():
    if not in_lab():
        _gait_pending.clear()
        return
    for index,patch in list(_gait_pending.items()):
        set_lane(index,patch)
        del _gait_pending[index]


def gait_timer():
    if not _gait_pending:return None
    if time.monotonic()<_gait_deadline:return .08
    flush_gait()
    return None


def load_gait_controls(index):
    global _gait_loading
    _gait_loading=True
    try:
        S.gait_count=len(current['gait'])
        S.gait_angle=current.get('angle',25)
        S.gait_lane=min(index,S.gait_count)
        row=_gait_pending.get(S.gait_lane,current['gait'][S.gait_lane-1])
        config,values=gait_config(row)
        for field in ('style','other','mix'):
            setattr(S,'gait_'+field,config[field])
        for field,value in values.items():
            setattr(S,'gait_'+field,value)
    finally:_gait_loading=False


def select_lane(scene,context):
    if not _gait_loading and scene==S and in_lab():load_gait_controls(scene.gait_lane)


def change_gait(field):
    def update(scene,context):
        global _gait_deadline
        if _gait_loading or scene!=S or not in_lab():return
        index=S.gait_lane
        row=dict(style=S.gait_style,other=S.gait_other,mix=S.gait_mix)
        preset=field in ('style','other','mix')
        if not preset:
            old=_gait_pending.get(index,current['gait'][index-1])
            row['params']={**old.get('params',{}),field:getattr(S,'gait_'+field)}
        _gait_pending[index]=row
        if preset:load_gait_controls(index)
        _gait_deadline=time.monotonic()+.20
        if not bpy.app.timers.is_registered(gait_timer):
            bpy.app.timers.register(gait_timer,first_interval=.22)
    return update


def register_gait():
    props=bpy.props
    scene=bpy.types.Scene
    scene.gait_count=props.IntProperty(name='Роботов',default=5,min=1,max=8)
    scene.gait_angle=props.FloatProperty(name='Ракурс, °',min=0,max=90,default=25,update=rotate_lanes)
    scene.gait_lane=props.IntProperty(name='Робот №',default=1,min=1,max=8,update=select_lane)
    items=[(k,v[0],k) for k,v in GAIT_STYLES.items()]
    for key,title in [('style','Стиль А'),('other','Стиль Б')]:
        setattr(scene,'gait_'+key,props.EnumProperty(name=title,items=items,update=change_gait(key)))
    scene.gait_mix=props.FloatProperty(name='Доля Б',min=0,max=1,update=change_gait('mix'))
    for key,(title,lo,hi,default) in GAIT_FIELDS.items():
        factory=props.IntProperty if key=='cycles' else props.FloatProperty
        setattr(scene,'gait_'+key,factory(name=title,min=lo,max=hi,default=default,update=change_gait(key)))


def draw_gait(col):
    box=col.box()
    box.label(text='Сравнение походок')
    row=box.row(align=True)
    row.prop(S,'gait_count')
    row.operator('mica.studio',text='Собрать').op='gait'
    if not in_lab():return
    box.prop(S,'gait_angle',slider=True)
    box.prop(S,'gait_lane')
    box.prop(S,'gait_style')
    box.prop(S,'gait_other')
    box.prop(S,'gait_mix',slider=True)
    row=box.row()
    row.operator('mica.studio',text='Сбросить').op='gait_reset'
    row.operator('mica.studio',text='Копия JSON').op='copy'
    for i,key in enumerate(GAIT_FIELDS):
        title={0:'Шаг и стопы',8:'Таз и корпус',14:'Руки',20:'Голова и фаза'}.get(i)
        if title:box.label(text=title)
        box.prop(S,'gait_'+key,slider=True)
