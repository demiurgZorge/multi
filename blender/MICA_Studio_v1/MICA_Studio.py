"""MICA Studio 1.0 | Blender Text Editor: Alt+P. No external modules.
CLI: python MICA_Studio.py demo | walk | wave side=L | motions | status | pose
     python MICA_Studio.py scene scenes/greeting.json
     python MICA_Studio.py add nod duration=2 reps=2
     python MICA_Studio.py frame 12 | pause | play | stop | original | shutdown
"""
import json,sys,os,socket,time,secrets,math
from pathlib import Path
PORT=8765
KEYPATH=Path.home()/'.mica-api-key'
def request(path,data=None,method=None):
    import urllib.request as http
    import urllib.error
    try:
        req=http.Request('http://127.0.0.1:%d/%s'%(PORT,path),data=None if data is None else json.dumps(data).encode(),
            headers={'X-MICA-Key':KEYPATH.read_text().strip(),'Content-Type':'application/json'},
            method=method or ('GET' if data is None else 'POST'))
        with http.build_opener(http.ProxyHandler({})).open(req,timeout=60) as ans:return json.load(ans)
    except urllib.error.HTTPError as exc:raise ValueError(exc.read().decode()) from None
    except OSError as exc:raise ConnectionError('Run MICA_Studio.py in Blender first. '+str(exc)) from None
def cli(args):
    k,*args=args or ['status']
    if k in ['--help','help','-h']:print(__doc__);return
    if k in ['scene','validate','compose']:
        out=request('compose' if k=='scene' else k,json.loads(Path(args[0]).read_text(encoding='utf-8-sig')))
    elif k in ['status','motions','timeline','pose','catalog']:out=request(k)
    elif k=='frame':out=request('frame/'+str(int(args[0])),{})
    elif k=='add' or args:
        add=k=='add'
        if add:k=args.pop(0)
        obj={'motion':k,'params':{}}
        for a in args:
            key,v=a.split('=',1)
            try:v=json.loads(v)
            except ValueError:pass
            (obj if key in ('start','duration','weight','fade_in','fade_out','priority','mode') else obj['params'])[key]=v
        out=request('add',obj) if add else request('compose',{'clips':[obj]})
    else:out=request(k,{})
    print(json.dumps(out,ensure_ascii=False,indent=2))
if 'bpy' not in sys.modules:
    if __name__=='__main__':
        try:cli(sys.argv[1:])
        except (ValueError,IndexError,OSError) as e:raise SystemExit(str(e) or 'See --help')
        raise SystemExit(0)
else:
    import bpy
    from math import sin,cos,pi,sqrt,radians
    from mathutils import Vector as V, Quaternion as Q
    
    def find_mica():
        required={'root','pelvis','spine','chest','neck','head'} | {
            name+suffix for name in ('thigh','shin','foot','clavicle','upper_arm','forearm','hand')
            for suffix in ('.L','.R')}
        current=bpy.context.scene
        candidates={}
        for scene in [current]+[s for s in bpy.data.scenes if s!=current]:
            for obj in scene.objects:
                if obj.type=='ARMATURE' and obj.pose and required.issubset(obj.pose.bones.keys()):
                    candidates.setdefault(obj.as_pointer(),(scene,obj))
        pairs=list(candidates.values())
        if not pairs:
            raise RuntimeError("В этом файле нет скелета с костями MICA. Откройте MICA_01.blend или MICA_Motions.blend.")
        local=[p for p in pairs if p[0]==current]
        active=bpy.context.active_object
        while active and active.type!='ARMATURE':
            active=active.parent
        chosen=[p for p in local if p[1]==active] or local or pairs
        if len(chosen)!=1:
            raise RuntimeError("Найдено несколько скелетов. Выберите робота в его сцене и повторите Alt+P.")
        scene,robot=chosen[0]
        if scene!=current:
            bpy.context.window.scene=scene
        print("MICA:",scene.name,robot.name)
        return scene,robot
    S,R=find_mica()
    B=R.data.bones
    P=R.pose.bones
    A=R.animation_data_create()
    if A.use_tweak_mode: raise RuntimeError("Сначала выйдите из NLA Tweak Mode")
    if A.action:
        A.action.use_fake_user=True
        if not A.action.get("mica_generated"):
            R["mica_original"]=A.action.name
            R["mica_range"]=[S.frame_start,S.frame_end,S.render.fps,S.render.fps_base]
            R["mica_slot"]=getattr(A,"action_slot_handle",0)
    # Durations in seconds. Translation is measured in rig space, metres on MICA 01.
    spec={}
    def reg(group,rows):
        for row in rows:
            code,title,dur,*extra=row
            spec[code]=dict(id=code,description=title,layer=group,duration=dur,params=extra[0] if extra else {})
    reg('base',[
     ('walk','Идти на месте',4,dict(steps=6,stride=.39)),
     ('walk_go','Идти вперёд',4,dict(steps=6,stride=.39)),
     ('run','Бежать на месте',2.5,dict(steps=6,stride=.68)),
     ('run_go','Бежать вперёд',2.5,dict(steps=6,stride=.68)),
     ('squat','Присесть и встать',2,dict(depth=.30,reps=1)),
     ('up','Прыгнуть вверх',2,dict(height=.28)),
     ('left','Прыгнуть влево',2,dict(height=.23,distance=.44)),
     ('right','Прыгнуть вправо',2,dict(height=.23,distance=.44)),
     ('forward','Прыгнуть вперёд',2,dict(height=.25,distance=.58)),
     ('back','Прыгнуть назад',2,dict(height=.18,distance=.32)),
     ('idle','Стоять в исходной позе',2)])
    reg('head',[
     ('look_left','Повернуть голову влево',2,dict(angle=50)),
     ('look_right','Повернуть голову вправо',2,dict(angle=50)),
     ('look_up','Поднять взгляд',1.5,dict(angle=23)),
     ('look_down','Опустить взгляд',1.5,dict(angle=31)),
     ('nod','Кивнуть',1.5,dict(angle=20,reps=2)),
     ('shake','Покачать головой в знак отрицания',1.5,dict(angle=27,reps=2)),
     ('tilt_head','Наклонить голову к плечу',2,dict(angle=19,side='L')),
     ('scan','Осмотреться по сторонам',3,dict(angle=48,reps=1))])
    reg('torso',[
     ('bow','Поклониться',2.5,dict(angle=34)),
     ('lean_back','Отклониться назад',2,dict(angle=13)),
     ('lean_side','Наклониться в сторону',2,dict(angle=18,side='L')),
     ('twist','Повернуть корпус',2,dict(angle=29,side='R')),
     ('breathe','Имитировать спокойное дыхание',4,dict(angle=2,reps=1)),
     ('shrug','Пожать плечами',1.5,dict(angle=15)),
     ('sway','Раскачивать корпус из стороны в сторону',3,dict(angle=10,reps=2))])
    reg('arm',[
     ('wave','Приветственно помахать рукой',2.5,dict(side='L',reps=2,angle=18)),
     ('raise_arm','Поднять руку над головой',2,dict(side='R',angle=158)),
     ('reach','Вытянуть руку вперёд',2,dict(side='R',angle=86)),
     ('spread','Отвести руку в сторону',2,dict(side='both',angle=85)),
     ('stop_sign','Показать раскрытую ладонь перед собой',2,dict(side='R',angle=65)),
     ('beckon','Подозвать движением предплечья',2,dict(side='R',angle=25,reps=2)),
     ('pump','Поднять согнутую руку в победном жесте',2,dict(side='R',angle=26,reps=2)),
     ('curl','Согнуть руку в локте',2,dict(side='both',angle=103,reps=1)),
     ('punch','Сделать прямой выпад рукой',1.25,dict(side='R',angle=85,reps=1)),
     ('sweep','Провести рукой перед собой',2,dict(side='L',angle=39)),
     ('guard','Поднять обе руки в защитную стойку',2,dict(angle=112))])
    reg('wrist',[
     ('wrist_flex','Согнуть запястье',1.5,dict(side='L',angle=38)),
     ('wrist_extend','Разогнуть запястье',1.5,dict(side='R',angle=34)),
     ('wrist_turn','Повернуть кисть вокруг оси предплечья',1.5,dict(side='L',angle=68)),
     ('wrist_wave','Покачать кистью',1.5,dict(side='R',angle=17,reps=2))])
    reg('fingers',[
     ('fist','Сжать пальцы в кулак',1.5,dict(side='R',angle=63)),
     ('point','Выпрямить указательный палец, согнуть остальные',2,dict(side='R',angle=62)),
     ('victory','Оставить открытыми два пальца',2,dict(side='L',angle=62)),
     ('thumb_up','Вытянуть большой палец при согнутых остальных',2,dict(side='R',angle=59)),
     ('tap','Пошевелить указательным пальцем',1.5,dict(side='R',angle=38,reps=3)),
     ('finger_roll','По очереди согнуть пальцы кисти',2,dict(side='both',angle=55,reps=1))])
    # Common limits. Limb side is anatomical.
    limits={'steps':(2,32),'stride':(.1,.72),'height':(.06,.36),'depth':(.04,.35),
            'distance':(.05,.70),'reps':(1,16),'angle':(0,165)}
    aliases={'jump_up':'up','jump_left':'left','jump_right':'right','jump_forward':'forward','jump_back':'back'}
    def travel_vector(k,p):
        if k in ('walk_go','run_go'):return V((0,-p['stride']*(p['steps']-1),0))
        return V({'left':(1,0,0),'right':(-1,0,0),'forward':(0,-1,0),'back':(0,1,0)}.get(k,(0,0,0)))*p.get('distance',0)
    def clip(x):return max(0,min(1,x))
    def smooth(x):
        x=clip(x);return x*x*(3-2*x)
    def curve(t,pts):
        for (x,a),(y,b) in zip(pts,pts[1:]):
            if t<=y:return a+(b-a)*smooth((t-x)/(y-x))
        return pts[-1][1]
    def X(a):return Q((1,0,0),radians(a))
    def Y(a):return Q((0,1,0),radians(a))
    def Z(a):return Q((0,0,1),radians(a))
    rest={b.name:b.matrix_local.to_quaternion() for b in B}
    sides=[(1,'.L'),(-1,'.R')]
    def pose(k,u0,p):
        t=32*u0
        # Displacements are measured from neutral ankle positions.
        root=V((0,0,0));feet={j:V((0,0,0)) for j,_ in sides}
        tilt={1:0,-1:0};swing=twist=lean=lift=roll=0.
        spread=9;elbow=13
        if k.startswith(('walk','run')):
            run=k.startswith('run')
            steps=p["steps"];stride=p["stride"];u=u0*(steps+2)-1
            # Smooth the first and last step. Every stance has a fixed world anchor.
            def pos(x):
                x=max(0,min(x,steps))
                return stride*(x*x/2 if x<1 else (steps-1-(steps-x)**2/2 if x>steps-1 else x-.5))
            c=pos(u);weight=smooth(u)*smooth(steps-u)
            root.y=-c
            root.x=(.028 if run else .049)*weight*cos(pi*u)
            root.z=weight*((-.049-.057*cos(2*pi*u)) if run else (-.034+.019*cos(2*pi*u)))
            swing=weight*sin(pi*u)*(39 if run else 23)
            twist=-swing*.17;lean=weight*(14 if run else 5)
            elbow+=weight*(61 if run else 10)
            half=1.9/6 if run else .58
            for j,side in sides:
                shift=0 if j==1 else 1
                prev=2*((u-shift-half)//2)+shift
                q=clip((u-prev-half)/(2-2*half))
                lo=pos(prev);hi=pos(prev+2)
                amount=clip((hi-lo)/stride)
                feet[j].y=-lo-(hi-lo)*smooth(q)
                feet[j].z=amount*(sin(pi*q)**2)*((.218+.095*cos(pi*q)) if run else .086)
                tilt[j]=amount*(sin(pi*q)**2)*((27+27*cos(pi*q)) if run else 10*cos(pi*q))
            if not k.endswith('_go'):
                root.y+=c
                for v in feet.values():v.y+=c
        elif k=='squat':
            a=p["depth"]/.318*curve((t*p["reps"])%32,[(0,0),(13,1),(17,1),(31,0)])
            root.z=-.318*a;root.y=.162*a
            lean=30*a;lift=86*a;elbow-=7*a
        elif k!="idle":
            jump_height=p["height"];v=travel_vector(k,p);dx,dy=v.x,v.y;p=clip((t-10)/8)
            w=curve(t,[(0,0),(7,-.10),(10,.07),(18,.93),(22,1.09),(31,1)])
            if 10<=t<=18:w=.07+.86*p
            root=v*w
            crouch=curve(t,[(0,0),(7,1),(10,0),(18,0),(21,.84),(31,0)])
            height=4*jump_height*p*(1-p)
            root.z=height-.245*crouch
            root.y+=.114*crouch
            lean=26*crouch+(9 if dy else 3)*sin(pi*p)
            roll=dx*curve(t,[(0,0),(7,-12),(11,12),(19,-10),(31,0)])
            lift=curve(t,[(0,0),(6,-39),(12,96),(15,103),(21,39),(31,0)])
            spread+=curve(t,[(0,0),(7,6),(13,28),(20,17),(31,0)])
            for j,_ in sides:
                feet[j]=v*p;feet[j].z=height+.115*sin(pi*p)**2
                tilt[j]=23*sin(pi*p)**2
        # Lower the hips just enough to keep both targets reachable.
        for j,side in sides:
            delta=B['foot'+side].head_local+feet[j]-B['thigh'+side].head_local
            L=B['thigh'+side].length+B['shin'+side].length-.00055
            root.z=min(root.z,delta.z+sqrt(max(0,L*L-(delta.x-root.x)**2-(delta.y-root.y)**2)))
        world={'root':Q(),'pelvis':Q(),'spine':X(lean*.52)@Z(twist*.5),
               'chest':Z(twist)@Y(roll)@X(lean),'neck':X(lean*.42),'head':X(lean*.2)@Y(roll*.4)}
        for j,side in sides:
            t0=B['thigh'+side];t1=B['shin'+side]
            d=B['foot'+side].head_local+feet[j]-t0.head_local-root
            axis=d.normalized();pole=V((j*.12,-1,0))
            pole=(pole-axis*axis.dot(pole)).normalized()
            along=(t0.length**2-t1.length**2+d.length_squared)/(2*d.length)
            knee=axis*along+pole*sqrt(max(0,t0.length**2-along**2))
            world['thigh'+side]=(t0.tail_local-t0.head_local).rotation_difference(knee)
            world['shin'+side]=(t1.tail_local-t1.head_local).rotation_difference(d-knee)
            world['foot'+side]=X(tilt[j])
            world['clavicle'+side]=world['chest']
            arm=lift+j*swing
            for name,angle,base in [('upper_arm',arm-4,28),('forearm',arm+elbow-12,26),('hand',arm+elbow-7,20)]:
                world[name+side]=Z(twist*.65)@X(-angle)@Y(j*(base-spread))
        rotations={}
        for name,q in world.items():
            parent=B[name].parent
            rel=world[parent.name].inverted()@q if parent else q
            rotations[name]=rest[name].inverted()@rel@rest[name]
        return rest['root'].inverted()@root,rotations
    I=Q()
    def local(name,q):
        return rest[name].inverted()@q@rest[name]
    def overlay(k,p,u):
        a=p['angle'];phase=2*pi*p.get('reps',1)*u
        wave=sin(phase);pulse=(1-cos(phase))*.5
        group=spec[k]['layer'];side=p.get('side','both');sgn=1 if side=='L' else -1
        out={}
        def put(n,q):out[n]=local(n,q)
        if group=='head':
            q={'look_left':Z(a),'look_right':Z(-a),'look_down':X(a),'look_up':X(-a),
               'tilt_head':Y(a*sgn),'nod':X(pulse*a),'shake':Z(a*wave),'scan':Z(a*wave)}[k]
            put('neck',I.slerp(q,.32));put('head',I.slerp(q,.68))
        elif group=='torso':
            if k=='shrug':
                for j,s in sides:put('clavicle'+s,Y(-a*j*pulse))
            else:
                q={'bow':X(a),'lean_back':X(-a),'lean_side':Y(a*sgn),'twist':Z(sgn*a),
                   'breathe':X(-a*pulse),'sway':Y(a*wave)}[k]
                put('spine',I.slerp(q,.55));put('chest',I.slerp(q,.45))
        else:
            for j,s in sides:
                if side!='both' and side!=s[-1]:continue
                if group=='arm':
                    if k=='wave':
                        upper=Y(-29*j);fore=Y(j*(-146+a*wave))
                    elif k in ['raise_arm','spread']:
                        upper=Y(j*(28-a));fore=Y(j*(26-a))
                    else:
                        # Absolute target relative to the character's shoulder girdle.
                        pitch,bend,abduct,yaw={
                          'reach':(a,4,5,0),'stop_sign':(a,40,7,0),
                          'beckon':(48,47+a*pulse,5,0),'pump':(88+a*pulse,66,16,0),
                          'curl':(7,a*pulse,10,0),'punch':(39+(a-39)*pulse,87*(1-pulse),7,0),
                          'sweep':(75,9,4,j*a*cos(pi*u)),'guard':(34,a,5,-j*9)
                        }[k]
                        upper=Z(yaw)@X(-pitch)@Y(j*(28-abduct))
                        fore=Z(yaw)@X(-pitch-bend)@Y(j*(26-abduct))
                    put('upper_arm'+s,upper);put('forearm'+s,upper.inverted()@fore)
                    if k=='stop_sign':put('hand'+s,X(-54))
                elif group=='wrist':
                    q={'wrist_flex':X(-a),'wrist_extend':X(a),
                       'wrist_turn':Q(B['hand'+s].tail_local-B['hand'+s].head_local,rad(j*a)),
                       'wrist_wave':Y(j*a*wave)}[k]
                    put('hand'+s,q)
                else:
                    for idx,digit in enumerate(('index','middle','ring','little','thumb')):
                        v=a
                        if k=='tap':v=a*pulse if idx==0 else 0
                        if k=='point' and idx==0 or k=='victory' and idx<2 or k=='thumb_up' and idx==4:v=0
                        if k=='finger_roll':v=a*sin(pi*clip((u*p['reps']%1-idx*.09)/.64))**2
                        for ph in (1,2,3):
                            angle=v*(.46 if idx==4 else 1)*[.87,1,.72][ph-1]
                            put(digit+'.0'+str(ph)+s,Q((.94,0,j*.34),rad(-angle)))
        return out
    rad=radians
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
        check(doc,'name fps clips version')
        if doc.get('version',1)!=1:raise ValueError('version 1 only')
        fps=int(num(doc.get('fps',16),8,60,'fps'))
        if fps!=doc.get('fps',16):raise ValueError('integer fps')
        if not isinstance(doc.get('clips'),list) or not 1<=len(doc['clips'])<=96:raise ValueError('1..96 clips')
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
    def sample(plan,f):
        offset=V((0,0,0));base=None;layers=[]
        for c in plan['clips']:
            t=f-c['a'];n=c['n'];k=c['motion'];p=c['params']
            if t<0:continue
            if t>=n:
                if c['base']:offset+=travel_vector(k,p)
            elif c['base']:base=pose(k,t/(n-1),p)
            else:layers.append(c)
        loc,qs=base or pose('idle',0,{})
        for c in sorted(layers,key=lambda c:c['priority']):
            t=f-c['a'];last=c['n']-1
            w=c['weight']*smooth(t/max(c['fi'],1))*smooth((last-t)/max(c['fo'],1))
            if w<=0:continue
            for name,q in overlay(c['motion'],c['params'],t/last).items():
                old=qs.get(name,I)
                qs[name]=old.slerp(q,w) if c['mode']=='replace' else old@I.slerp(q,w)
        return loc+rest['root'].inverted()@offset,qs
    def timeline(plan):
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
            p=m['params'];base=m['layer']=='base'
            names=sorted(neutral if base else overlay(k,p,.5))
            result[k]=dict(**m,bones=names,start_pose='neutral' if base else 'inherited',
                           end_pose='neutral' if base else 'inherited',start_position=[0,0,0],end_position=vec(travel_vector(k,p)),
                           mode='base' if base else 'replace' if m['layer'] in ('arm','fingers') else 'add')
        return dict(version=1,units='meters, seconds; +X left, -Y forward, +Z up',fps=16,
            pose_definition='neutral = rest-relative local WXYZ, inherited = underlying layers. Bone masks shown for default side.',
            neutral={b.name:vec(neutral.get(b.name,I)) for b in B},motions=result)
    
    docs={'demo': {'name': 'demo', 'version': 1, 'fps': 16, 'clips': [{'motion': 'walk', 'start': 0, 'duration': 6, 'params': {'steps': 10}}, {'motion': 'wave', 'start': 1, 'duration': 3, 'params': {'side': 'L', 'reps': 3}}, {'motion': 'look_right', 'start': 2, 'duration': 2.5, 'params': {}}, {'motion': 'fist', 'start': 3, 'duration': 2, 'params': {'side': 'R'}}, {'motion': 'squat', 'start': 6, 'duration': 2, 'params': {}}, {'motion': 'nod', 'start': 6.3, 'duration': 1.5, 'params': {}}, {'motion': 'run', 'start': 8, 'duration': 2.5, 'params': {}}, {'motion': 'left', 'start': 10.5, 'duration': 2, 'params': {}}, {'motion': 'right', 'start': 12.5, 'duration': 2, 'params': {}}, {'motion': 'up', 'start': 14.5, 'duration': 2, 'params': {}}]}, 'greeting': {'name': 'greeting', 'version': 1, 'fps': 16, 'clips': [{'motion': 'walk_go', 'start': 0, 'duration': 8, 'params': {'steps': 12, 'stride': 0.32}}, {'motion': 'wave', 'start': 2, 'duration': 3, 'params': {'side': 'L'}}, {'motion': 'look_right', 'start': 3, 'duration': 3, 'params': {}}, {'motion': 'nod', 'start': 4, 'duration': 1.5, 'params': {'reps': 1}}]}, 'travel': {'name': 'travel', 'version': 1, 'fps': 16, 'clips': [{'motion': 'walk_go'}, {'motion': 'squat'}, {'motion': 'run_go'}, {'motion': 'up'}, {'motion': 'forward'}, {'motion': 'right'}, {'motion': 'left'}, {'motion': 'back'}]}, 'hands': {'name': 'hands', 'version': 1, 'fps': 16, 'clips': [{'motion': 'breathe', 'start': 0, 'duration': 8, 'params': {'reps': 3}}, {'motion': 'reach', 'start': 0, 'duration': 5, 'params': {'side': 'R'}}, {'motion': 'point', 'start': 0.6, 'duration': 2, 'params': {}}, {'motion': 'fist', 'start': 2.6, 'duration': 1.8, 'params': {}}, {'motion': 'wave', 'start': 1, 'duration': 4, 'params': {'side': 'L'}}, {'motion': 'finger_roll', 'start': 1, 'duration': 3, 'params': {'side': 'L'}}, {'motion': 'look_right', 'start': 2, 'duration': 3, 'params': {}}, {'motion': 'bow', 'start': 5, 'duration': 3, 'params': {}}]}, 'blend': {'name': 'blend', 'version': 1, 'fps': 16, 'clips': [{'motion': 'walk', 'start': 0, 'duration': 7, 'params': {'steps': 10}}, {'motion': 'spread', 'start': 0.5, 'duration': 4, 'params': {'side': 'L'}}, {'motion': 'wave', 'start': 2.5, 'duration': 3, 'params': {'side': 'L'}, 'priority': 5, 'fade_in': 1, 'fade_out': 0.6}, {'motion': 'tilt_head', 'start': 1, 'duration': 4, 'params': {}, 'weight': 0.6}, {'motion': 'nod', 'start': 2, 'duration': 3, 'params': {}}]}}
    def assign(action):
        A.action=action
        if bpy.app.version >= (4,4,0):
            if not len(action.slots):action.slots.new('OBJECT',R.name)
            A.action_slot=action.slots[0]
    def reset():
        for b in P:
            b.rotation_mode='QUATERNION'
            b.rotation_quaternion=I;b.location=(0,0,0);b.scale=(1,1,1)
    def original():
        action=bpy.data.actions.get(R.get('mica_original',''))
        if not action:raise ValueError('Original action unavailable')
        assign(action);reset()
        a,b,rate,base=R['mica_range']
        S.frame_start=int(a);S.frame_end=int(b);S.render.fps=int(rate);S.render.fps_base=base
        S.frame_set(int(a));R['motion_current']='original'
    def bake(doc,start=1):
        global current,plan
        candidate=norm(doc)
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
        if R.get('motion_current')=='original':raise ValueError('Select Studio animation first')
        t=S.frame_current
        event={'start':(t-1)/plan['fps'],**c}
        return {**current,'clips':current['clips']+[event]}
    def install():
        global current,plan
        previous=bpy.app.driver_namespace.get('_mica_api')
        if previous:previous.close()
        stop_preview()
        if A.action and A.action.get('studio_json'):
            current=json.loads(A.action['studio_json']);plan=norm(current)
        else:bake(docs['demo'])
        for k,v in docs.items():
            name='MICA_'+k+'.json'
            if not bpy.data.texts.get(name):bpy.data.texts.new(name).write(json.dumps(v,indent=2))
        for name in ['MICA_PT_Motion','MICA_OT_Choose','MICA_PT_Studio','MICA_OT_Studio']:
            cls=getattr(bpy.types,name,None)
            if cls:bpy.utils.unregister_class(cls)
        for cls in [MICA_OT_Studio,MICA_PT_Studio]:bpy.utils.register_class(cls)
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
                stop_preview()
                if self.op=='original':original()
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
        bl_label='MICA Studio 1.0'
        bl_category='MICA'
        bl_space_type='VIEW_3D'
        bl_region_type='UI'
        @classmethod
        def poll(cls,context):
            try:return context.scene==S and context.scene.objects.get(R.name)==R
            except ReferenceError:return False
        def draw(self,context):
            col=self.layout.column()
            def button(label,k):col.operator('mica.studio',text=label).op=k
            col.label(text='HTTP 8765  '+('ON' if bpy.app.driver_namespace.get('_mica_api') else 'OFF'))
            col.label(text=str(R.get('motion_current',''))+' / '+str(S.frame_end)+' кадров')
            for k,label in [('demo','Демо на месте'),('greeting','Идти и махать'),('hands','Руки и пальцы'),('blend','Смешивание'),('travel','С перемещением'),('original','Исходный взмах')]:button(label,k)
            col.separator()
            col.prop(S,'mica_pick');col.prop(S,'mica_side');col.prop(S,'mica_len')
            button('Только это движение','single');button('Добавить с текущего кадра','add')
            col.separator()
            col.prop_search(S,'mica_text',bpy.data,'texts')
            button('Собрать из JSON','text');button('Копировать сцену в новый JSON','copy')
            col.label(text='Пробел: старт / пауза')
    # All Blender operations and nonblocking I/O run on the main thread.
    class LocalMica:
        def __init__(self):
            self.playing=False
            self.clients={}
            self.server=socket.socket()
            if os.name=='nt':
                self.server.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            else:
                self.server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            self.server.bind(('127.0.0.1',PORT))
            self.server.listen(8)
            self.server.setblocking(False)
            self.key=secrets.token_hex(24)
            with open(KEYPATH,'w',opener=lambda p,f:os.open(p,f,0o600)) as file:
                file.write(self.key)
            self.tickfn=self.tick
            self.cleanup=self.close
            self.quit=False
            bpy.app.handlers.load_pre.append(self.cleanup)
            bpy.app.timers.register(self.tickfn,first_interval=.01)
        def close(self,*args):
            self.quit=True
            self.server.close()
            for c in list(self.clients):self.drop(c)
            if bpy.app.timers.is_registered(self.tickfn) and not args==('timer',):
                bpy.app.timers.unregister(self.tickfn)
            if self.cleanup in bpy.app.handlers.load_pre:bpy.app.handlers.load_pre.remove(self.cleanup)
            if bpy.app.driver_namespace.get('_mica_api') is self:bpy.app.driver_namespace.pop('_mica_api')
            try:
                if KEYPATH.read_text()==self.key:KEYPATH.unlink()
            except OSError:pass
        def drop(self,c):
            self.clients.pop(c,None)
            c.close()
        def status(self):
            return dict(robot=R.name,motion=R.get('motion_current','original'),frame=S.frame_current,
                        fps=S.render.fps/S.render.fps_base,end=S.frame_end,playing=self.playing)
        def play(self):
            self.start=time.monotonic()
            self.first=S.frame_current
            self.playing=True
        def command(self,raw,body):
            parts=raw.decode('latin1').split('\r\n')
            method,path,_=parts[0].split()
            headers={}
            for line in parts[1:]:
                key,value=line.split(':',1)
                headers[key.lower()]=value.strip()
            if headers.get('host') not in ('127.0.0.1:'+str(PORT),'localhost:'+str(PORT)) or 'origin' in headers or not secrets.compare_digest(headers.get('x-mica-key','').encode(),self.key.encode()):
                return 403,{'error':'Use local CLI or X-MICA-Key'}
            name=path[1:]
            if method=='GET':
                if name=='status':return 200,self.status()
                if name=='motions':return 200,{k:x['description'] for k,x in spec.items()}
                if name=='catalog':return 200,catalog()
                if name=='timeline':return 200,dict(source=current,**timeline(plan)) if R.get('motion_current')!='original' else (dict(source=None,name='original'))
                if name=='pose':
                    bpy.context.view_layer.update()
                    return 200,dict(**self.status(),space='world',bones={b.name:dict(head=list(R.matrix_world@b.head),tail=list(R.matrix_world@b.tail),matrix=[list(row) for row in R.matrix_world@b.matrix]) for b in P})
            if method!='POST':return 404,{'error':'Unknown route'}
            if name=='shutdown':
                self.quit=True;return 200,{'server':'stopping'}
            name=aliases.get(name,name)
            if bpy.context.scene!=S or R.mode=='EDIT':return 409,{'error':'Use MICA scene in Object Mode'}
            if name in ('compose','validate','add'):
                doc=json.loads(body.decode('utf-8-sig'))
                if name=='add':
                    if not isinstance(doc,dict):raise ValueError('Expected clip object')
                    doc=append_clip(doc)
                candidate=norm(doc)
                if name=='validate':return 200,timeline(candidate)
                t=S.frame_current if name=='add' else 1
                stop_preview();bake(doc,t);self.play()
            elif name in docs or name in spec:
                stop_preview();bake(docs.get(name) or single(name));self.play()
            elif name=='original':stop_preview();original();self.play()
            elif name.startswith('frame/'):
                frame=int(name[6:])
                if not S.frame_start<=frame<=S.frame_end:return 400,{'error':'Frame outside action'}
                stop_preview();S.frame_set(frame)
            elif name=='stop':stop_preview();S.frame_set(S.frame_start)
            elif name=='pause':stop_preview()
            elif name=='play':
                stop_preview()
                if S.frame_current>=S.frame_end:S.frame_set(S.frame_start)
                self.play()
            else:return 404,{'error':'Unknown route'}
            return 200,self.status()
        def tick(self):
            try:
                return self.poll()
            except Exception as exc:
                print('MICA API stopped:',exc)
                self.close('timer')
                return None
        def poll(self):
            if self.quit:
                self.close('timer');return None
            if self.playing and not bpy.app.background and bpy.context.screen and bpy.context.screen.is_animation_playing:self.playing=False
            if self.playing:
                f=self.first+int((time.monotonic()-self.start)*S.render.fps/S.render.fps_base)
                if f>=S.frame_end:self.playing=False
                if S.frame_current!=f:S.frame_set(min(f,S.frame_end))
            for _ in range(4):
                if len(self.clients)>=8:break
                try:c,_=self.server.accept()
                except BlockingIOError:break
                c.setblocking(False)
                self.clients[c]=[time.monotonic(),b'',None]
            for c,(at,data,out) in list(self.clients.items()):
                if time.monotonic()-at>3:self.drop(c);continue
                try:
                    if out is None:
                        chunk=c.recv(8192)
                        if not chunk:self.drop(c);continue
                        data+=chunk
                        if len(data)>147456:self.drop(c);continue
                        if b'\r\n\r\n' not in data:
                            self.clients[c][1]=data;continue
                        raw,body=data.split(b'\r\n\r\n',1)
                        try:
                            hdr={r.split(b':',1)[0].lower():r.split(b':',1)[1].strip() for r in raw.split(b'\r\n')[1:]}
                            n=int(hdr.get(b'content-length',b'0'))
                            if not 0<=n<=131072 or b'transfer-encoding' in hdr:raise ValueError('Use Content-Length up to 128 KiB')
                            if len(body)<n:
                                self.clients[c][1]=data;continue
                            code,obj=self.command(raw,body[:n])
                        except (ValueError,TypeError) as exc:code,obj=400,{'error':str(exc)}
                        except Exception as exc:code,obj=500,{'error':str(exc)}
                        payload=json.dumps(obj).encode()
                        out=('HTTP/1.1 %d %s\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: %d\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n'%(code,'OK' if code==200 else 'Error',len(payload))).encode()+payload
                        self.clients[c][2]=out
                    rest=out[c.send(out):]
                    if not rest:self.drop(c)
                    else:self.clients[c][2]=rest
                except BlockingIOError:continue
                except OSError:self.drop(c)
            return .016 if self.playing or self.clients else .045
    
    install()
