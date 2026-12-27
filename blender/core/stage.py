"""Compile a v2 scenario without changing any Blender data."""
def coords(raw,n):
    if not isinstance(raw,list) or len(raw)!=n: raise ValueError(f'Expected {n} coordinates')
    return V([num(x,-100,100,'coordinate') for x in raw]+[0]*(3-n))


def stage_plan(doc):
    check(doc,'version name fps duration actors props events')
    if doc.get('version')!=2: raise ValueError('Stage version must be 2')
    fps = num(doc.get('fps',16),8,60,'fps')
    if type(fps)!=int: raise ValueError('Integer fps required')
    size = round(num(doc.get('duration'),.5,120,'duration')*fps)
    actors,props = doc['actors'],doc.get('props',{})
    if not isinstance(actors,dict) or not isinstance(props,dict) or not 1<=len(actors)<=6 or len(props)>24 or size>1920:
        raise ValueError('Use 1..6 actors, <=24 props and <=1920 frames')
    if actors.keys() & props.keys(): raise ValueError('Duplicate stage name')
    tracks,clips,circles,objects = {},{},{},{}
    for k,actor in actors.items():
        check(actor,'at yaw clips')
        tracks[k] = [(coords(actor.get('at'),2),radians(num(actor.get('yaw',0),-360,360,'yaw')),None)]*size
        if not isinstance(actor.get('clips',[]),list):raise ValueError('Expected actor clips')
        clips[k] = list(actor.get('clips',[]))
    for key,obj in props.items():
        check(obj,'kind at radius width')
        kind = obj.get('kind','item')
        if kind not in ('item','door','obstacle'): raise ValueError('Unknown prop kind')
        pos = coords(obj.get('at'),2 if kind=='obstacle' else 3)
        if kind=='obstacle': circles[key] = (pos,num(obj.get('radius',.25),.05,3,'radius')+.37)
        objects[key] = [(pos,0.)]*size
    events = doc.get('events',[])
    if not isinstance(events,list) or len(events)>96: raise ValueError('Expected up to 96 events')
    jobs,report,lines = [],[],[]
    for e in events:
        check(e,'action actor target start duration to side partner motion text angle stop')
        k,op = e.get('actor'),e.get('action')
        a = round(num(e.get('start',0),0,120,'start')*fps)
        z = a+round(num(e.get('duration',2),.25,120,'duration')*fps)
        if k not in actors or z>size or z-a<4: raise ValueError('Check actor or event timing')
        jobs.append((a,z,k,op,e))
    jobs.sort(key=lambda job:job[0])
    busy = {}
    def reserve(key,a,z):
        if busy.get(key,0)>a: raise ValueError('Overlapping actions: '+str(key))
        busy[key]=z
    for a,z,k,op,e in jobs:
        target = e.get('target')
        start,yaw,_ = tracks[k][a]
        row = dict(e,start_frame=a+1,last_frame=z,duration=(z-a)/fps)
        report.append(row)
        if op in ('give','open','place','take'):
            reserve(('prop',target),a,z)
        if op in ('walk_to','turn_to','carry'):
            if target is not None and target not in tracks and target not in objects:
                raise ValueError('Unknown navigation target')
            if target is not None and 'to' in e: raise ValueError('Use either target or to')
            reserve(('move',k),a,z)
            if target in objects: dest = objects[target][a][0].copy()
            elif target in tracks: dest = tracks[target][a][0].copy()
            else: dest = coords(e.get('to'),2)
            dest.z=0
            path = [start]
            if op!='turn_to':
                stop = num(e.get('stop',.46 if target else 0),0,10,'stop')
                end = dest+(start-dest).normalized()*min(stop,(start-dest).length)
                path = route(start,end,list(circles.values()))
            travel(tracks[k],a,z,path,dest if op=='turn_to' or target else None)
            row['path'] = [vec(v) for v in path]
        elif op in ('say','together'):
            people = [k]
            if op=='say':
                text=e.get('text')
                if not isinstance(text,str) or not 1<=len(text)<=160: raise ValueError('Expected dialogue text')
                lines.append((a,z,k,text))
                if target in actors: clips[target].append(dict(motion='tilt_head',start=a/fps,duration=(z-a)/fps,params=dict(angle=8)))
            else:
                if target not in actors or target==k: raise ValueError('Expected a partner')
                people.append(target)
            for who in people:
                clips[who].append(dict(motion='nod' if op=='say' else e.get('motion','front_squat'),
                                       start=a/fps,duration=(z-a)/fps,**({'params':dict(angle=9,reps=1)} if op=='say' else {})))
        elif op not in ('take','give','place','open','handshake'):
            raise ValueError('Unknown stage action: '+str(op))
    samples = {}
    for k,track in tracks.items():
        layer = norm(dict(fps=fps,clips=clips[k] or [dict(motion='idle',duration=size/fps)]))
        if layer['end']>size: raise ValueError('Clip exceeds stage')
        for c in layer['clips']:
            if c['base'] and c['motion']!='idle':
                if travel_vector(c['motion'],c['params']).length or any(t[2] for t in track[c['a']:c['a']+c['n']]):
                    raise ValueError('Use walk_to for travel. Keep base actions separate from walking.')
        samples[k] = [sample(layer,i,t[2]) for i,t in enumerate(track)]
    contacts = choreograph(jobs,tracks,objects,props,samples,size)
    for row in report:
        track=tracks[row['actor']]
        for label,f in [('start',row['start_frame']-1),('end',row['last_frame']-1)]:
            row[label+'_position']=vec(track[f][0])
            row[label+'_yaw']=math.degrees(track[f][1])
    info = dict(name=str(doc.get('name','Stage'))[:60],fps=fps,frames=size,duration=size/fps,events=report,
                props={key:dict(start=vec(t[0][0]),end=vec(t[-1][0]),angle=math.degrees(t[-1][1])) for key,t in objects.items()})
    return dict(name=info['name'],fps=fps,end=size,report=info,tracks=tracks,samples=samples,objects=objects,lines=lines,contacts=contacts)


def aim(frame,pose_data,side,point,weight,grip):
    """Solve shoulder and elbow in rig space. The palm tip is the contact point."""
    if weight<=0: return
    origin,yaw,_=frame
    loc,rot=pose_data
    goal=Q((0,0,1),-yaw)@(point-origin)
    suffix='.'+side
    arm,fore,hand=['%s%s'%(b,suffix) for b in ('upper_arm','forearm','hand')]
    # Accumulate parent deformation, including any simultaneous torso gesture.
    q=Q()
    offset=rest['root']@loc
    for name in ('root','pelvis','spine','chest','clavicle'+suffix):
        pivot=B[name].head_local
        child=q@rest[name]@rot.get(name,I)@rest[name].inverted()
        offset += q@pivot-child@pivot
        q=child
    d=goal-(offset+q@B[arm].head_local)
    length=d.length
    l1,l2=B[arm].length,B[fore].length+B[hand].length
    if not abs(l1-l2)+.001 < length < l1+l2:
        raise ValueError('Unreachable contact %s at %s (%.3f m). Move closer.'%(side,vec(point),length))
    axis=d.normalized()
    pole=V((.55 if side=='L' else -.55,0,-1))
    pole=(pole-axis*pole.dot(axis)).normalized()
    along=(l1*l1-l2*l2+length*length)/(2*length)
    elbow=axis*along+pole*sqrt(max(0,l1*l1-along*along))
    for name,direction in ((arm,elbow),(fore,d-elbow),(hand,d-elbow)):
        target=(B[name].tail_local-B[name].head_local).rotation_difference(direction)
        rot[name]=rot.get(name,I).slerp(local(name,q.inverted()@target),weight)
        q=target
    if grip:
        for name,value in overlay('fist',dict(side=side,angle=43),0).items():
            rot[name]=rot.get(name,I).slerp(value,weight*grip)


# The handle projects from the front of the panel. Place the knuckles
# above the handle so the fingers wrap down its far side.
HANDLE_Y = .065
HANDLE_RADIUS = .023
KNUCKLE_HEIGHT = HANDLE_RADIUS + .022


def choreograph(jobs,tracks,objects,props,samples,size):
    owners={}
    contacts=[]
    def slot(k,s):
        pos,yaw,_=tracks[k][f]
        return pos+Q((0,0,1),yaw)@V((.21 if s=='L' else -.21,-.38,1.14))
    for f in range(size):
        hands={}
        def contact(k,s,pt,w=1,g=1):
            if s not in ('L','R') or (k,s) in hands:
                raise ValueError('Invalid or occupied hand: '+k)
            hands[k,s]=(pt,w,g)
        for a,z,k,op,e in jobs:
            if not a<=f<z: continue
            s=e.get('side','R')
            obj=e.get('target')
            t=(f-a)/(z-a-1)
            if op=='carry':
                if not any(owner[0]==k for owner in owners.values()): raise ValueError('Take an item before carrying')
                continue
            if op in ('say','walk_to','turn_to','together'): continue
            if op=='handshake':
                if obj not in tracks or obj==k: raise ValueError('Expected handshake partner')
                mid=(tracks[k][f][0]+tracks[obj][f][0])*.5
                mid.z=1.16+.036*sin(6*pi*t)
                w=smooth(t*4)*smooth((1-t)*4)
                for actor in (k,obj): contact(actor,s,mid,w,.55)
                continue
            if obj not in props: raise ValueError('Unknown prop: '+str(obj))
            kind=props[obj].get('kind','item')
            if kind!=('door' if op=='open' else 'item'): raise ValueError('Wrong kind for '+op)
            pos,angle=objects[obj][a]
            held=owners.get(obj)
            if op=='open':
                angle+=radians(num(e.get('angle',60),-150,150,'angle'))*smooth((t-.2)/.6)
                point=pos+Q((0,0,1),angle)@V((num(props[obj].get('width',.35),.15,2,'width'),HANDLE_Y,KNUCKLE_HEIGHT))
                contact(k,s,point,smooth(5*t)*smooth(5*(1-t)))
                objects[obj][f]=(pos,angle)
            elif op=='take':
                if held: raise ValueError('Item already held')
                point=pos.lerp(slot(k,s),smooth((t-.5)*2))
                contact(k,s,point,smooth(2*t),smooth((t-.3)*4))
                objects[obj][f]=(point,0)
                if f==z-1: owners[obj]=(k,s)
            else:
                if held!=(k,s): raise ValueError('Actor must hold '+obj+' in '+s)
                if op=='place':
                    point=slot(k,s).lerp(coords(e.get('to'),3),smooth(t*2))
                    contact(k,s,point,smooth(2*(1-t)),smooth((.7-t)*4))
                    if f==z-1: del owners[obj]
                else:
                    other=e.get('partner')
                    if other not in tracks or other==k: raise ValueError('Expected recipient')
                    mid=(tracks[k][f][0]+tracks[other][f][0])*.5
                    mid.z=1.14
                    point=slot(k,s).lerp(mid,smooth(t*2)) if t<=.5 else mid.lerp(slot(other,s),smooth(t*2-1))
                    contact(k,s,point if t<.5 else mid,smooth((1-t)*2),smooth((.65-t)*5))
                    contact(other,s,point if t>.5 else mid,smooth(t*2),smooth((t-.35)*5))
                    if f==z-1: owners[obj]=(other,s)
                objects[obj][f]=(point,0)
        for obj,(k,s) in owners.items():
            if any(a<=f<z and e.get('target')==obj and op in ('take','give','place') for a,z,_,op,e in jobs):continue
            point=slot(k,s)
            contact(k,s,point)
            objects[obj][f]=(point,0)
        for (k,s),(point,w,g) in hands.items():
            aim(tracks[k][f],samples[k][f],s,point,w,g)
            if w>=.99999: contacts.append((f,k,s,point))
        if f+1<size:
            for tr in objects.values():tr[f+1]=tr[f]
    return contacts
