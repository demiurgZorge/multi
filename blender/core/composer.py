def num(v,lo,hi,key):
    if type(v) not in [int,float] or not lo<=v<=hi:raise ValueError(f'{key}: {lo} .. {hi}')
    return v
def check(obj,allowed):
    if not isinstance(obj,dict):raise ValueError('Expected a JSON object')
    unknown=set(obj)-set(allowed.split())
    if unknown:raise ValueError('Unknown fields: '+', '.join(sorted(unknown)))
def params(k,raw):
    defaults=spec[k]['params']
    check(raw,' '.join(defaults))
    p={**defaults,**raw}
    for key,v in p.items():
        if key=='side':
            if v not in (['L','R'] if spec[k]['layer'] in ('head','torso') else ['L','R','both']):raise ValueError('side: L / R / both')
        else:
            lo,hi=limits[key]
            if key=='angle':hi=min(hi,defaults[key]*1.35)
            if key=='stride' and k.startswith('walk'):hi=.48
            num(v,lo,hi,key)
            if key in ('steps','reps') and type(v)!=int:raise ValueError(key+' must be an integer')
    return p
def vec(v):return [round(x,6) for x in v]
def norm(doc):
    if isinstance(doc,dict) and 'boxing' in doc:return boxing_plan(doc)
    if isinstance(doc,dict) and 'gait' in doc:return gait_plan(doc)
    if isinstance(doc,dict) and 'actors' in doc:return stage_plan(doc)
    doc=expand(doc)
    check(doc,'name fps clips version')
    if doc.get('version',1)!=1:raise ValueError('version 1 only')
    fps=int(num(doc.get('fps',16),8,60,'fps'))
    if fps!=doc.get('fps',16):raise ValueError('integer fps')
    if not isinstance(doc.get('clips'),list) or not 1<=len(doc['clips'])<=768:raise ValueError('1..768 clips')
    clips=[];end=0;busy=[]
    for idx,c in enumerate(doc['clips']):
        check(c,'motion start duration params priority weight mode fade_in fade_out')
        k=c.get('motion')
        if not isinstance(k,str):raise ValueError('motion must be a string')
        k=aliases.get(k,k)
        if k not in spec:raise ValueError('Unknown motion: '+k)
        item=spec[k];base=item['layer']=='base'
        p=params(k,c.get('params',{}))
        a=round(num(c.get('start',end/fps),0,120,'start')*fps)
        n=round(num(c.get('duration',item['duration']),.25,120,'duration')*fps)
        if n<4 or a+n>min(1920,120*fps):raise ValueError('Minimum 4 frames. Max 120s / 1920 frames')
        if n<4*p.get('reps',1) or n<3*p.get('steps',1):raise ValueError('Too few frames for steps/reps')
        if base:
            if any(max(a,l)<min(a+n,r) for l,r in busy):raise ValueError('Overlapping base motions: '+k)
            if set(c)&{'mode','weight','fade_in','fade_out','priority'}:raise ValueError('Base uses its own ease-in/out. Use params.')
            busy.append((a,a+n))
        default='replace' if item['layer'] in ['arm','fingers'] else 'add'
        mode=c.get('mode',default)
        if mode not in ('add','replace'):raise ValueError('Use add or replace')
        fade=min(.32,(n-1)*.24/fps)
        fi=num(c.get('fade_in',fade),0,n/fps,'fade_in')*fps
        fo=num(c.get('fade_out',fade),0,n/fps,'fade_out')*fps
        if fi+fo>n+.00001:raise ValueError('Fade durations exceed clip length')
        clips.append(dict(motion=k,a=a,n=n,params=p,base=base,mode=mode,weight=num(c.get('weight',1),0,1,'weight'),
                          priority=num(c.get('priority',0),-100,100,'priority'),fi=fi,fo=fo))
        end=max(end,a+n)
    return dict(name=str(doc.get('name','MICA'))[:60],fps=fps,clips=clips,end=end)
def sample(plan,f,underlying=None):
    offset=V((0,0,0));base=None;layers=[]
    for c in plan['clips']:
        t=f-c['a'];n=c['n'];k=c['motion'];p=c['params']
        if t<0:continue
        if t>=n:
            if c['base']:offset+=travel_vector(k,p)
        elif c['base']:base=pose(k,t/(n-1),p)
        else:layers.append(c)
    loc,qs=underlying or base or pose('idle',0,{})
    for c in sorted(layers,key=lambda c:c['priority']):
        t=f-c['a'];last=c['n']-1
        w=c['weight']*smooth(t/max(c['fi'],1))*smooth((last-t)/max(c['fo'],1))
        if w<=0:continue
        for name,q in overlay(c['motion'],c['params'],t/last).items():
            old=qs.get(name,I)
            qs[name]=old.slerp(q,w) if c['mode']=='replace' else old@I.slerp(q,w)
    return loc+rest['root'].inverted()@offset,qs
def timeline(plan):
    if 'report' in plan:return plan['report']
    events=[];poses={}
    def snapshot(i):
        key=str(i+1)
        if key not in poses:
            loc,rot=sample(plan,i)
            poses[key]=dict(root=vec(rest['root']@loc),local_wxyz={name:vec(rot.get(name,I)) for name in B.keys()})
        return key
    for c in plan['clips']:
        a=c['a'];z=a+c['n']-1
        def position(i):return vec(rest['root']@sample(plan,i)[0])
        events.append(dict(motion=c['motion'],start_frame=a+1,last_frame=z+1,duration=c['n']/plan['fps'],
                           start_position=position(a),end_position=position(z),start_pose=snapshot(a),end_pose=snapshot(z),params=c['params']))
    return dict(name=plan['name'],fps=plan['fps'],frames=plan['end'],duration=plan['end']/plan['fps'],events=events,poses=poses)
def catalog():
    _,neutral=pose('idle',0,{})
    result={}
    for k,m in spec.items():
        if k in recipes:continue
        p=m['params'];base=m['layer']=='base'
        names=sorted(neutral if base else overlay(k,p,.5))
        result[k]=dict(**m,bones=names,start_pose='neutral' if base else 'inherited',
                       end_pose='neutral' if base else 'inherited',start_position=[0,0,0],end_position=vec(travel_vector(k,p)),
                       mode='base' if base else 'replace' if m['layer'] in ('arm','fingers') else 'add')
    for k,parts in recipes.items():
        names=sorted(set().union(*(result[c['motion']]['bones'] if 'side' not in c['params'] else set(overlay(c['motion'],params(c['motion'],c['params']),.5)) for c in parts)))
        result[k]=dict(**spec[k],bones=names,parts=parts,start_pose='inherited',end_pose='inherited',start_position=[0,0,0],end_position=[0,0,0],mode='recipe')
    return dict(version=2,units='meters, seconds; +X left, -Y forward, +Z up',fps=16,
        pose_definition='neutral = rest-relative local WXYZ, inherited = underlying layers. Bone masks shown for default side.',
        neutral={b.name:vec(neutral.get(b.name,I)) for b in B},motions=result)
