"""Plan a path for a disc on the XY plane. Test entire segments, including shortcuts."""
import heapq


def clear_segment(a,b,circles):
    d = b-a
    for center,radius in circles:
        u = clip((center-a).dot(d)/max(d.length_squared,1e-12))
        if (center-a-u*d).length < radius-1e-6:
            return False
    return True


def route(start,end,circles):
    if clear_segment(start,end,circles): return [start,end]
    nodes = [start,end]
    # Circumscribe each disc so an edge between adjacent vertices clears it.
    for center,radius in circles:
        for i in range(12):
            angle = pi*i/6
            nodes.append(center+V((cos(angle),sin(angle),0))*((radius+.01)/cos(pi/12)))
    queue = [(0,0,[0])]
    best = {0:0}
    while queue:
        cost,i,path = heapq.heappop(queue)
        if i==1: return [nodes[j] for j in path]
        if cost>best[i]: continue
        for j,b in enumerate(nodes):
            score = cost+(nodes[i]-b).length
            if score < best.get(j,math.inf) and clear_segment(nodes[i],b,circles):
                best[j] = score
                heapq.heappush(queue,(score,j,path+[j]))
    raise ValueError('No clear path. Check endpoints and clearance.')


def heading(yaw,d):
    angle = math.atan2(d.x,-d.y)
    return yaw+(angle-yaw+pi)%(2*pi)-pi if d.length>1e-5 else yaw


def travel(track,a,z,path,face):
    # track entries are (world origin, yaw, optional local walk pose).
    yaw = track[a][1]
    segments = []
    for u,v in zip(path,path[1:]):
        length = (v-u).length
        if length<1e-5: continue
        target = heading(yaw,v-u)
        if abs(target-yaw)>.001: segments.append((u,yaw,target,None,abs(target-yaw)*.23))
        steps = max(2,math.ceil(length/.4)+1)
        segments.append((u,target,target,dict(steps=steps,stride=length/(steps-1)),length+.45))
        yaw = target
    if face is not None:
        target = heading(yaw,face-path[-1])
        if abs(target-yaw)>.001: segments.append((path[-1],yaw,target,None,abs(target-yaw)*.23))
        yaw = target
    minimum = [3*part[3]['steps'] if part[3] else 3 for part in segments]
    spare = z-a-sum(minimum)
    if spare<0: raise ValueError('Increase navigation duration for steps and turns')
    weight = sum(part[4] for part in segments)
    cursor = a
    for i,(u,y0,y1,gait,w) in enumerate(segments):
        extra = min(spare,round(spare*w/weight))
        count = minimum[i]+extra
        spare -= extra
        weight -= w
        for f in range(count):
            t = f/(count-1)
            loc,rot = pose('walk_go',t,gait) if gait else (None,None)
            if gait:
                offset = rest['root']@loc
                step = V((0,offset.y,0))
                track[cursor] = (u+Q((0,0,1),y0)@step,y0,(rest['root'].inverted()@(offset-step),rot))
            else:
                track[cursor] = (u,y0+(y1-y0)*smooth(t),None)
            cursor+=1
    track[cursor:] = [(path[-1],yaw,None)]*(len(track)-cursor)
