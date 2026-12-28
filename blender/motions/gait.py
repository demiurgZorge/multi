"""Periodic treadmill gait. Distances in cm, angles in degrees."""
GAIT_FIELDS = {
    'cycles': ('Циклов за 10 с', 4, 13, 9),
    'stride': ('Шаг, см', 12, 48, 39),
    'lift': ('Подъём стопы, см', 3, 23, 8.6),
    'support': ('Опора, %', 51, 70, 58),
    'foot': ('Перекат стопы, °', 0, 20, 10),
    'width': ('Разведение стоп, см', -5, 9, 0),
    'knee': ('Колени наружу, °', -5, 28, 7),
    'ease': ('Плавность переноса, %', 0, 100, 50),
    'drop': ('Приседание, см', 1, 15, 3.4),
    'bounce': ('Пружинистость, см', 0, 6, 1.9),
    'sway': ('Смещение таза, см', 0, 10, 4.9),
    'lean': ('Наклон вперёд, °', -6, 28, 5),
    'twist': ('Разворот плеч, °', 0, 20, 4),
    'roll': ('Покачивание плеч, °', -12, 12, 2),
    'swing': ('Размах рук, °', 0, 60, 23),
    'spread': ('Руки в стороны, °', 3, 30, 9),
    'elbow': ('Сгиб локтей, °', 0, 85, 23),
    'arm_phase': ('Сдвиг рук, °', -90, 90, 0),
    'wrist_lag': ('Запаздывание кисти, °', 0, 40, 6),
    'asymmetry': ('Баланс рук, %', -50, 50, 0),
    'pitch': ('Наклон головы, °', -18, 32, 1),
    'yaw': ('Повороты головы, °', 0, 30, 2),
    'nod': ('Кивки, °', 0, 12, 1),
    'phase': ('Начальная фаза, °', 0, 360, 0),
}
GAIT_STYLES = {
    'neutral': ('Обычная', {}),
    'elegant': ('Элегантная', dict(cycles=8, stride=43, sway=2.5, lean=1, swing=14,
                  bounce=1.1, width=-4, wrist_lag=22, pitch=-4, ease=82, roll=1)),
    'mechanical': ('Механическая', dict(cycles=7, stride=32, swing=12, elbow=5,
                   roll=0, lift=14, ease=100, foot=0, sway=1, twist=0, nod=0, yaw=0, wrist_lag=0)),
    'military': ('Строевая', dict(cycles=10, stride=44, lean=0, pitch=-6, lift=18,
                 swing=48, elbow=4, spread=6, sway=2, twist=2, foot=3, wrist_lag=0)),
    'tired': ('Усталая', dict(cycles=5, stride=25, lean=21, pitch=26, swing=9,
              elbow=9, arm_phase=-35, lift=4, support=66, drop=9, roll=9, nod=6)),
    'athletic': ('Спортивная', dict(cycles=12, elbow=65, swing=34, lean=12,
                  bounce=4, lift=14, stride=46, drop=6, twist=10)),
    'sneaky': ('Крадущаяся', dict(cycles=6, lean=24, drop=14, elbow=69, lift=14,
                support=68, swing=10, yaw=19, width=3, pitch=-5)),
    'heavy': ('Тяжёлая', dict(cycles=6, width=8, knee=23, sway=9, drop=8,
               bounce=4, roll=10, spread=22, twist=9, nod=5)),
    'nervous': ('Нервная', dict(cycles=13, stride=19, swing=13, elbow=47, pitch=9,
                 yaw=21, arm_phase=27, asymmetry=38, nod=4)),
    'proud': ('Важная', dict(cycles=7, stride=41, lean=-5, pitch=-14, roll=6,
              twist=12, spread=15, swing=25, lift=11)),
}


def gait_config(raw):
    check(raw,'style other mix params')
    style=raw.get('style','neutral')
    other=raw.get('other','neutral')
    if style not in GAIT_STYLES or other not in GAIT_STYLES:
        raise ValueError('Unknown gait style')
    mix=num(raw.get('mix',0),0,1,'mix')
    params=raw.get('params',{})
    check(params,' '.join(GAIT_FIELDS))
    values={}
    for key,(_,lo,hi,default) in GAIT_FIELDS.items():
        a=GAIT_STYLES[style][1].get(key,default)
        b=GAIT_STYLES[other][1].get(key,default)
        value=num(params.get(key,a+(b-a)*mix),lo,hi,key)
        values[key]=round(value) if key=='cycles' else value
    return dict(style=style,other=other,mix=mix,params=params.copy()),values


def gait_pose(p,t):
    # A full cycle contains one left and one right step. During support the
    # horizontal velocity relative to the treadmill is constant.
    u=2*p['cycles']*t+p['phase']/180
    angle=pi*u
    c,s=cos(angle),sin(angle)
    root=V((p['sway']*c,0,-p['drop']+p['bounce']*cos(2*angle)))*.01
    feet,tilt={},{}
    half=p['support']*.01
    length=p['stride']*.01
    for j,side in sides:
        x=(u-(0 if j==1 else 1)+half)%2
        q=clip((x-2*half)/(2-2*half))
        # Transfer curve with selectable ease, fixed endpoints.
        ease=p['ease']*.01
        progress=(1-ease)*q+ease*q*q*q*(10-15*q+6*q*q)
        travel=x-half if x<2*half else half*(1-2*progress)
        height=sin(pi*q)**2
        feet[j]=V((j*p['width']*.01,length*travel,.01*p['lift']*height))
        tilt[j]=min(p['foot'],p['lift']*2.1)*height*cos(pi*q)
    world=leg_solution(root,feet,tilt,p['knee'])
    lean=p['lean']
    twist=-p['twist']*s
    roll=p['roll']*c
    head=Z(p['yaw']*s)@X(p['pitch']+p['nod']*cos(2*angle))
    world.update(spine=X(lean*.52)@Z(twist*.5),
                 chest=Z(twist)@Y(roll)@X(lean),
                 neck=X(lean*.4)@I.slerp(head,.45).normalized(),head=head)
    for j,side in sides:
        world['clavicle'+side]=world['chest']
        amp=j*p['swing']*(1+j*p['asymmetry']*.01)
        # When a foot travels back relative to the hips, the same arm goes forward.
        phase=angle+radians(p['arm_phase'])
        arm=amp*sin(phase)
        wrist=amp*sin(phase-radians(p['wrist_lag']))
        for name,pitch,base in [('upper_arm',arm-4,28),
                                ('forearm',arm+p['elbow']-12,26),
                                ('hand',wrist+p['elbow']-7,20)]:
            world[name+side]=Z(twist*.65)@X(-pitch)@Y(j*(base-p['spread']))
    return local_solution(root,world)


def gait_plan(doc):
    check(doc,'version name gait angle')
    num(doc.get('angle',25),0,90,'angle')
    if doc.get('version')!=3:raise ValueError('Gait version 3 required')
    rows=doc.get('gait')
    if not isinstance(rows,list) or not 1<=len(rows)<=8:
        raise ValueError('Expected 1..8 gait profiles')
    count=len(rows)
    tracks,samples,profiles={},{},{}
    for i,row in enumerate(rows):
        config,values=gait_config(row)
        key=str(i+1)
        profiles[key]=dict(**config,values=values)
        tracks[key]=[(V(((i-(count-1)/2)*1.36,0,0)),0,None)]*160
        samples[key]=[gait_pose(values,f/160) for f in range(160)]
    return dict(name='gait',fps=16,end=160,tracks=tracks,samples=samples,objects={},lines=[],
                report=dict(name='gait',fps=16,frames=160,duration=10,profiles=profiles))
