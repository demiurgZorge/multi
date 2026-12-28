def install():
    global current,plan
    green_studio(source_scene)
    previous=bpy.app.driver_namespace.get('_mica_api')
    if previous:previous.close()
    stop_preview()
    if A.action and A.action.get('studio_json'):
        current=json.loads(A.action['studio_json']);plan=norm(current)
    else:bake(docs['demo'])
    for k,v in docs.items():
        name='MICA_'+k+'.json'
        if not bpy.data.texts.get(name):bpy.data.texts.new(name).write(json.dumps(v,indent=2,ensure_ascii=False))
    for name in ['MICA_OT_studio','MICA_PT_Motion','MICA_OT_Choose','MICA_PT_Studio','MICA_OT_Studio']:
        cls=getattr(bpy.types,name,None)
        if cls:bpy.utils.unregister_class(cls)
    for cls in [MICA_OT_Studio,MICA_PT_Studio]:bpy.utils.register_class(cls)
    register_gait()
    props=bpy.props
    bpy.types.Scene.mica_pick=props.EnumProperty(name='Движение',items=[(k,x['description'],k) for k,x in spec.items()])
    bpy.types.Scene.mica_side=props.EnumProperty(name='Сторона',items=[('auto','Из базы',''),('L','Левая',''),('R','Правая',''),('both','Обе','')])
    bpy.types.Scene.mica_len=props.FloatProperty(name='Секунды (0 = из базы)',default=0,min=0,max=60)
    bpy.types.Scene.mica_text=props.StringProperty(name='Текст',default='MICA_demo.json')
    if not bpy.app.background:
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':area.spaces.active.show_region_ui=True
    if os.environ.get('MICA_OFFLINE')!='1':
        try:bpy.app.driver_namespace['_mica_api']=LocalMica()
        except OSError as exc:print('MICA HTTP offline:',exc)
class MICA_OT_Studio(bpy.types.Operator):
    bl_idname='mica.studio'
    bl_label='MICA Studio'
    op:bpy.props.StringProperty()
    def execute(self,context):
        try:
            if self.op in ('waiter','mica','cat'):
                set_character(self.op)
                return {'FINISHED'}
            if self.op=='gait_reset':
                _gait_pending.pop(S.gait_lane,None)
                set_lane(S.gait_lane,dict(style=S.gait_style))
                load_gait_controls(S.gait_lane)
                return {'FINISHED'}
            flush_gait()
            stop_preview()
            if self.op=='gait':start_gait(S.gait_count)
            elif self.op=='original':original()
            elif self.op=='text':
                item=bpy.data.texts.get(S.mica_text)
                if not item:raise ValueError('Выберите открытый JSON')
                bake(json.loads(item.as_string().lstrip('\ufeff')))
            elif self.op in ['single','add']:
                c={'motion':S.mica_pick}
                if S.mica_len:c['duration']=S.mica_len
                if S.mica_side!='auto' and 'side' in spec[S.mica_pick]['params']:c['params']={'side':S.mica_side}
                if self.op=='single':bake({'name':S.mica_pick,'clips':[c]})
                else:bake(append_clip(c),S.frame_current)
            elif self.op=='copy':
                item=bpy.data.texts.new('MICA_current.json')
                item.write(json.dumps(current,indent=2,ensure_ascii=False));S.mica_text=item.name
            else:bake(docs[self.op])
        except Exception as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}
        return {'FINISHED'}
class MICA_PT_Studio(bpy.types.Panel):
    bl_idname='MICA_PT_Studio'
    bl_label='MICA Studio 2.0'
    bl_category='MICA'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    @classmethod
    def poll(cls,context):
        try:return context.scene==S and (S!=source_scene or context.scene.objects.get(R.name)==R)
        except ReferenceError:return False
    def draw(self,context):
        col=self.layout.column()
        def button(label,k):col.operator('mica.studio',text=label).op=k
        col.label(text='HTTP 8765  '+('ON' if bpy.app.driver_namespace.get('_mica_api') else 'OFF'))
        col.label(text=(plan['name'] if S!=source_scene else str(R.get('motion_current','')))+' / '+str(S.frame_end)+' кадров')
        row=col.row(align=True)
        for skin,title in [('mica','MICA'),('waiter','Официант'),('cat','Кот')]:
            row.operator('mica.studio',text=title,depress=character()==skin).op=skin
        draw_gait(col)
        for k,label in [('tabby_walk','Шаг и приветствие'),('boxing','Бой с тенью'),('demo','Демо на месте'),('greeting','Идти и махать'),('hands','Руки и пальцы'),('blend','Смешивание'),('travel','С перемещением'),('route','Обойти препятствие'),('exchange','Передача и диалог'),('door','Открыть дверь'),('duet','Совместное действие'),('original','Исходный взмах')]:button(label,k)
        col.separator()
        col.prop(S,'mica_pick');col.prop(S,'mica_side');col.prop(S,'mica_len')
        button('Только это движение','single');button('Добавить с текущего кадра','add')
        col.separator()
        col.prop_search(S,'mica_text',bpy.data,'texts')
        button('Собрать из JSON','text');button('Копировать сцену в новый JSON','copy')
        col.label(text='Пробел: старт / пауза')
# All Blender operations and nonblocking I/O run on the main thread.
