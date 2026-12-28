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
    world=leg_solution(root,feet,tilt)
    world.update(spine=X(lean*.52)@Z(twist*.5),
                 chest=Z(twist)@Y(roll)@X(lean),neck=X(lean*.42),head=X(lean*.2)@Y(roll*.4))
    for j,side in sides:
        world['clavicle'+side]=world['chest']
        arm=lift+j*swing
        for name,angle,base in [('upper_arm',arm-4,28),('forearm',arm+elbow-12,26),('hand',arm+elbow-7,20)]:
            world[name+side]=Z(twist*.65)@X(-angle)@Y(j*(base-spread))
    return local_solution(root,world)


def leg_solution(root,feet,tilt,knee_angle=None):
    # Lower the hips just enough to keep both targets reachable.
    for j,side in sides:
        delta=B['foot'+side].head_local+feet[j]-B['thigh'+side].head_local
        L=B['thigh'+side].length+B['shin'+side].length-.00055
        root.z=min(root.z,delta.z+sqrt(max(0,L*L-(delta.x-root.x)**2-(delta.y-root.y)**2)))
    world={'root':Q(),'pelvis':Q()}
    for j,side in sides:
        t0=B['thigh'+side];t1=B['shin'+side]
        d=B['foot'+side].head_local+feet[j]-t0.head_local-root
        axis=d.normalized();pole=V((j*(.12 if knee_angle is None else math.tan(radians(knee_angle))),-1,0))
        pole=(pole-axis*axis.dot(pole)).normalized()
        along=(t0.length**2-t1.length**2+d.length_squared)/(2*d.length)
        knee=axis*along+pole*sqrt(max(0,t0.length**2-along**2))
        world['thigh'+side]=(t0.tail_local-t0.head_local).rotation_difference(knee)
        world['shin'+side]=(t1.tail_local-t1.head_local).rotation_difference(d-knee)
        world['foot'+side]=X(tilt[j])
    return world


def local_solution(root,world):
    rotations={}
    for name,q in world.items():
        parent=B[name].parent
        rel=world[parent.name].inverted()@q if parent else q
        rotations[name]=rest[name].inverted()@rel@rest[name]
    return rest['root'].inverted()@root,rotations
I=Q()
def local(name,q):
    return rest[name].inverted()@q@rest[name]
def boxing_wrist(side,direction,extension):
    """Roll around the strike axis independently of elbow flexion.

    Transport a reference frame from straight ahead. The forearm never
    points backwards during a punch, even in the high guard.
    """
    from mathutils import Matrix
    j=1 if side=='.L' else -1
    hand=B['hand'+side]
    forward=(hand.tail_local-hand.head_local).normalized()
    across=j*(B['little.01'+side].head_local-B['index.01'+side].head_local)
    normal=across.cross(forward).normalized()
    def basis(f,palm):
        return Matrix((f.cross(palm),f,palm)).transposed()
    aim=direction.normalized()
    roll=radians(-38+116*extension)
    palm=V((0,-1,0)).rotation_difference(aim)@V((-j*cos(roll),0,-sin(roll)))
    return (basis(aim,palm)@basis(forward,normal).transposed()).to_quaternion()


def finger_rotations(side,digit,angle):
    """Return rest-space joint deltas for a mirrored MICA hand."""
    angle=min(angle,66)  # Limit flexion before the tips curl back into the palm.
    hand=B['hand'+side]
    forward=(hand.tail_local-hand.head_local).normalized()
    across=(B['little.01'+side].head_local-B['index.01'+side].head_local).normalized()
    # Across points towards the little finger. Flexion closes towards the palm.
    axis=across if side=='.L' else -across
    if digit!='thumb':
        close=smooth((angle-43)/19)
        return [Q(axis,rad(angle*(base+extra*close))) for base,extra in
                ((.87,.31),(1,.36),(.72,.16))]

    # Oppose the thumb across the palm, then bend its two distal joints.
    palm=axis.cross(forward).normalized()
    amount=min(angle/58,1)
    thumb=B['thumb.01'+side]
    straight=thumb.tail_local-thumb.head_local
    previous=Q()
    joints=[]
    close=smooth((angle-43)/19)
    for x,y,z in ((.03-.26*close,.88,.47),(.74-.51*close,.42+.34*close,.52),(.92,-.12+.43*close,.37)):
        direction=x*across+y*palm+z*forward
        target=I.slerp(straight.rotation_difference(direction),amount)
        joints.append(previous.inverted()@target)
        previous=target
    return joints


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
                if k in ('guard','punch'):
                    bone=B['forearm'+s]
                    aim=fore@(bone.tail_local-bone.head_local)
                    wrist=boxing_wrist(s,aim,pulse if k=='punch' else 0)
                    put('hand'+s,fore.inverted()@wrist)
                if k=='stop_sign':put('hand'+s,X(-54))
            elif group=='wrist':
                q={'wrist_flex':X(a),'wrist_extend':X(-a),
                   'wrist_turn':Q(B['hand'+s].tail_local-B['hand'+s].head_local,rad(j*a)),
                   'wrist_wave':Y(j*a*wave)}[k]
                put('hand'+s,q)
            else:
                for idx,digit in enumerate(('index','middle','ring','little','thumb')):
                    v=a
                    if k=='tap':v=a*pulse if idx==0 else 0
                    if k=='point' and idx==0 or k=='victory' and idx<2 or k=='thumb_up' and idx==4:v=0
                    if k=='finger_roll':v=a*sin(pi*clip((u*p['reps']%1-idx*.09)/.64))**2
                    for ph,q in enumerate(finger_rotations(s,digit,v),1):
                        put(digit+'.0'+str(ph)+s,q)
    return out
rad=radians
