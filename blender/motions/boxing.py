"""Shadow boxing. One beat is 40 frames, hit times specify maximum extension."""
PUNCHES = {'jab','cross','hook_L','hook_R','wide_L','wide_R','body_L','body_R'}


def boxing_pose(f, hits, escape, move, advance, fists):
    last = hits[-1][0]
    out = clip((f-last-2)/(37-last))
    sign = 1 if move.x>0 else -1
    dodge = sin(pi*out)**2
    dip = dodge * {'slip':.07,'roll':.245,'pull':.045}[escape]
    sidebend = sign*dodge*{'slip':21,'roll':-17*cos(pi*out),'pull':9}[escape]
    turn,drive,low = -12,0,0
    arms = {}
    for impact,kind in hits:
        t = f-impact
        if not -5<t<5:continue
        j = 1 if kind=='jab' or kind.endswith('_L') else -1
        arc = kind not in ('jab','cross')
        power = smooth((t+5)/5) if t<0 else smooth((5-t)/5)
        wind = sin(pi*clip((t+5)/4))**2
        turn += j*((11 if arc else 5)*wind-(39 if arc else 25)*power)
        drive += power
        if kind.startswith('body'):low += power
        if j in arms and arms[j][1]>power:continue
        arms[j] = kind,power,wind,t

    # Each shuffle moves the leading foot first. Subtract the travelling
    # object origin to hold the planted ankle fixed in world coordinates.
    forward=V((0,-advance,0))
    pos=forward*smooth(f/8)+move*smooth(out)
    feet={}
    for j,side in sides:
        a=clip((f-(0 if j==1 else 4))/4)
        b=clip(2*out-(0 if j==sign else 1))
        foot=forward*smooth(a)+move*smooth(b)-pos
        foot+=V((.043*j,-.176*j,.055*sin(pi*a)**2+.078*sin(pi*b)**2))
        feet[j]=foot
    root=V((.038*sin(pi*f/10)+sign*.064*dodge,
            -.058*drive+(.095 if escape=='pull' else .025)*dodge,
            -.099+.021*cos(pi*f/5)-dip-.075*low))
    world=leg_solution(root,feet,{-1:0,1:0},14)
    lean=9+drive*7+low*9+dodge*(-17 if escape=='pull' else 13)
    world.update(spine=Y(sidebend*.55)@X(lean*.56)@Z(turn*.43),
                 chest=Y(sidebend)@X(lean)@Z(turn),
                 neck=Y(sidebend*.7)@X(lean*.55)@Z(turn*.25),
                 head=Y(sidebend*.45)@X(6+drive*2)@Z(turn*.10))
    for j,suffix in sides:
        world['clavicle'+suffix]=world['chest']
        # Unit directions for upper arm and forearm in the guarded stance.
        upper=V((-.12*j,-.61,-.78)).normalized()
        fore=V((-.24*j,-.30,.93)).normalized()
        if j in arms:
            kind,power,wind,t=arms[j]
            if kind in ('jab','cross'):
                u=V((-.13*j,-1,.19))
                v=V((-.30*j,-1,.48))
            else:
                # Raise the elbow outside the guard, then sweep across centre.
                wide=kind.startswith('wide')
                body=kind.startswith('body')
                phase=clip((t+4)/5)
                arc=radians((64 if wide else 75)-phase*(68 if wide else 56))
                u=V((j*sin(arc),-cos(arc),-.38 if body else .20))
                v=V((-j*(.30+.71*phase),-.85 if wide else -.23,-.16 if body else .12))
                upper=upper.lerp(V((.76*j,-.31,-.55)),wind*.74)
                fore=fore.lerp(V((.23*j,-.78,.54)),wind*.68)
            upper=upper.lerp(u.normalized(),power).normalized()
            fore=fore.lerp(v.normalized(),power).normalized()
        for name,direction in [('upper_arm',upper),('forearm',fore)]:
            bone=B[name+suffix]
            world[bone.name]=(bone.tail_local-bone.head_local).rotation_difference(direction)
        world['hand'+suffix]=boxing_wrist(suffix,fore,arms[j][1] if j in arms else 0)
    loc,rot=local_solution(root,world)
    rot.update(fists)
    return pos,(loc,rot)


def boxing_plan(doc):
    check(doc,'name fps camera boxing')
    beats=doc['boxing']
    if doc.get('fps')!=16 or not isinstance(beats,list) or not 1<=len(beats)<=24:
        raise ValueError('Use 16 fps and 1..24 boxing combinations')
    camera=doc.get('camera')
    check(camera,'lens near far azimuth')
    num(camera.get('lens'),24,85,'lens')
    near=num(camera.get('near'),3,12,'near')
    num(camera.get('far'),near,15,'far')
    num(camera.get('azimuth'),-360,360,'azimuth')
    fists=overlay('fist',dict(side='both',angle=62),0)
    origin=V((0,0,0))
    track,poses,events=[],[],[]
    for beat in beats:
        check(beat,'advance hits exit move')
        advance=num(beat.get('advance'),0,.34,'advance')
        move=coords(beat.get('move'),2)
        hits=beat.get('hits')
        escape=beat.get('exit')
        if escape not in ('roll','slip','pull') or abs(move.x)<.2 or move.length>.64:
            raise ValueError('Expected a lateral exit of 0.2..0.64 m')
        if not isinstance(hits,list) or len(hits) not in (2,3):raise ValueError('Expected 2 or 3 punches')
        start=len(track)
        last=1
        for hit in hits:
            if not isinstance(hit,list) or len(hit)!=2 or hit[1] not in PUNCHES:
                raise ValueError('Invalid punch')
            last=whole(hit[0],last+6,23,'impact')
            events.append(dict(frame=start+last+1,motion=hit[1]))
        events.append(dict(frame=start+last+3,motion=escape,move=vec(move)))
        for f in range(40):
            delta,sample_data=boxing_pose(f,hits,escape,move,advance,fists)
            track.append((origin+delta,0,None))
            poses.append(sample_data)
        origin=track[-1][0]
    n=len(track)
    return dict(name='boxing',fps=16,end=n,tracks={'Boxer':track},samples={'Boxer':poses},
                objects={},lines=[],report=dict(name='boxing',frames=n,fps=16,duration=n/16,events=events))


def boxing_camera(cam,scene,candidate,settings):
    track=candidate['tracks']['Boxer']
    cam.data.type='PERSP'
    cam.data.lens=settings['lens']
    cam.rotation_mode='QUATERNION'
    previous=None
    for i in range(len(track)):
        t=i/(len(track)-1)
        angle=2*pi*t+radians(settings['azimuth'])
        radius=settings['near']+(settings['far']-settings['near'])*(.5-.5*cos(4*pi*t))
        # Smooth follow keeps head slips and body feints visible.
        center=V((0,-.12,.87))
        for j in range(-16,17):
            center+=track[max(0,min(len(track)-1,i+j))][0]*((17-abs(j))/289)
        cam.location=center+V((radius*sin(angle),-radius*cos(angle),.73+.43*sin(2*pi*t)))
        q=(center-cam.location).to_track_quat('-Z','Y')
        if previous and previous.dot(q)<0:q.negate()
        cam.rotation_quaternion=q
        previous=q
        for prop in ('location','rotation_quaternion'):
            cam.keyframe_insert(data_path=prop,frame=i+1)
    for event in candidate['report']['events']:
        scene.timeline_markers.new(event['motion'],frame=event['frame'])
