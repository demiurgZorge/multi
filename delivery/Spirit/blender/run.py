"""Spirit A/B runner. Start Blender in background. See the JSON handoff block."""
import argparse, json, math, random, sys, struct
from pathlib import Path
from math import pi, sin, cos, sqrt, radians
import bpy, bmesh
from mathutils import Vector, Vector as V, Quaternion as Q, Matrix

if not bpy.app.background:
    raise RuntimeError('Use a separate background process')
root = Path(__file__).resolve().parents[1]
doc = json.loads((root/'shots_en_16fps.json').read_text(encoding='utf-8-sig'))
cli = argparse.ArgumentParser()
mode = cli.add_mutually_exclusive_group()
mode.add_argument('--render',action='store_true')
mode.add_argument('--check',action='store_true')
mode.add_argument('--sample',action='store_true',help='Only render the middle frame of each Blender shot')
cli.add_argument('--shot',choices=[x['id'] for x in doc['shots']])
args = cli.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
selected=[]
requested_fx=set()
cursor=0
for item in doc['assets'].values():
    if not (root/item['file']).is_file():
        raise FileNotFoundError(item['file'])
for shot in doc['shots']:
    sid=shot['id']
    p=shot['production']
    assert shot['in']==cursor and shot['out']-cursor==shot['frames']>0, sid
    cursor=shot['out']
    if 'neural' in p:
        anchor=shot['anchor']['file']
        assert p['neural']['start_image']==anchor
        with (root/anchor).open('rb') as image:
            header=image.read(26)
        assert header[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',header[16:])==(*doc['resolution'],8,2), anchor
    if p['pipeline']=='neural':
        assert 'blender' not in p
        continue
    bl=p['blender']
    assert bl['output'] in ('depth','rgb')
    assert bl['sequence']==f"renders/{sid}/{bl['output']}/%04d.png"
    assert bl['frame_start']==shot['in']+1 and bl['frame_end']==shot['out']
    if bl['output']=='depth':
        assert p['neural']['control']==bl['sequence'] and bl['depth_m'][0]<bl['depth_m'][1]
    assert bl['form'] in ('A','B')
    if args.shot and args.shot!=sid:
        continue
    selected.append(shot)
    if bl['form']=='A':
        for path in bl['tracks']:
            value=doc
            for token in path.split('.'):
                value=value[int(token)] if token.isdigit() else value[token]
    else:
        assert bl['script']=='blender/effects.py'
        assert set(bl['effects']) <= {'appear','mist','extinguish','black'}
        requested_fx.update(bl['effects'])
assert cursor==doc['frames']
if not selected:
    print('I2V only: use the RGB anchor directly.')
    sys.exit(0)
cfg=doc['world']['space']
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.unit_settings.system='METRIC'
s.render.engine='CYCLES'
s.cycles.samples=24
s.cycles.max_bounces=1
s.cycles.use_denoising=False
s.render.resolution_x,s.render.resolution_y=doc['resolution']
s.render.resolution_percentage=100
s.render.fps=doc['fps']
s.render.image_settings.file_format='PNG'
s.render.use_file_extension=True
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
rng=random.Random(cfg['seed'])
u=rng.uniform
def group(name):
    global col
    col=bpy.data.collections.new(name)
    s.collection.children.link(col)
def obj(name,data):
    o=bpy.data.objects.new(name,data)
    col.objects.link(o)
    return o
def mat(name,c):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*c,1)
    m.roughness=.95
    return m
rocks=[mat('Sandstone %02d'%i,(.48*k,.175*k,.079*k)) for i,k in enumerate([.62,.95,1.18,.8,1.32])]
sand=mat('Ochre sand',(.61,.34,.17))
cave=[mat('Shale %02d'%i,(.28*k,.205*k,.17*k)) for i,k in enumerate([.6,.75,.93,1,1.2])]
bark=mat('Bark',(.104,.042,.022))
leaf=mat('Juniper',(.055,.098,.048))
ink=mat('Red iron oxide',(.126,.020,.009))
chalk=mat('Chalk',(.81,.58,.34))
def mesh(name,vs,fs,m):
    data=bpy.data.meshes.new(name)
    data.from_pydata(vs,[],fs)
    data.update()
    o=obj(name,data)
    data.materials.append(m)
    return o
def panel(v,m,name='Stratum'):
    return mesh(name,v,[(0,1,2),(0,2,3)],m)
def strip(a,b,palette):
    for j in range(len(a)-1):
        panel([a[j],a[j+1],b[j+1],b[j]],rng.choice(palette))
def stone(pos,r,m,name='Rock',n=8):
    vs=[]
    for h,k in [(-1,.79),(.45,1),(1,.72)]:
        for i in range(n):
            a=2*pi*i/n
            vs.append(Vector(pos)+Vector((cos(a)*r[0]*k*u(.8,1.12),sin(a)*r[1]*k*u(.85,1.1),r[2]*(h+u(-.12,.12)))))
    fs=[(i+j,(i+1)%n+j,(i+1)%n+j+n,i+j+n) for j in (0,n) for i in range(n)]
    return mesh(name,vs,fs+[tuple(reversed(range(n))),tuple(range(n*2,n*3))],m)
def line(pts,r,m,name='Stroke'):
    d=bpy.data.curves.new(name,'CURVE')
    d.dimensions='3D'
    d.bevel_depth=r
    d.bevel_resolution=1
    d.use_fill_caps=True
    sp=d.splines.new('POLY')
    sp.points.add(len(pts)-1)
    for a,b in zip(sp.points,pts):a.co=(*b,1)
    o=obj(name,d)
    d.materials.append(m)
    return o
group('01 • Canyon')
trail=cfg['trail_xyz']
w=cfg['trail_half_width']
prev=None
for x,y,z in trail:
    row=[(x+dx,y,z+h) for dx,h in [(-6,-10),(-4,-.12),(-w,0),(w,0),(5,1),(14,10)]]
    if prev:
        for i in range(5):
            panel([prev[i],prev[i+1],row[i+1],row[i]],sand if i==2 else rng.choice(rocks))
    prev=row
for a,b in zip(trail,trail[1:]):
    for i in range(33):
        x,y,z=Vector(a).lerp(Vector(b),u(0,1))
        side=rng.choice([-1,1])
        r=u(.06,.55)
        stone((x+side*(w+r+u(.03,1.1)),y,z),[r,r*.8,r*.65],rng.choice(rocks))
for i in range(20):
    stone((u(-52,-17),u(6,39),-10),(u(3,7),u(4,7),u(7,15)),rng.choice(rocks),'Mesa')
tree=Vector(cfg['juniper'])
line([tree-Vector((0,0,.7)),tree],.18,bark,"Root")
for branch in [[(0,0,0),(-.36,0,.83),(-.19,0,1.35),(.47,.04,1.87),(.73,0,2.45)], [(-.26,0,.95),(-1,0,1.44),(-1.33,0,2.12)], [(-.2,0,1.3),(0,.3,2.54),(-.4,.3,2.92)],[(.32,0,1.8),(1,0,1.75),(1.48,0,2.06)]]:
    for j,(a,b) in enumerate(zip(branch,branch[1:])):
        line([tree+Vector(a),tree+Vector(b)],.154/(j+1),bark,'Branch')
    for _ in range(9):
        stone(tree+Vector(branch[-1])+Vector((u(-.57,.57),u(-.35,.35),u(-.17,.17))),(.47,.43,.34),leaf,'Needles')
group('02 • Portal')
sections=cfg['tunnel_y_center_halfwidth_height']
_,cx,r,h=sections[0]
# Outer ridge of each half of the opening follows the first tunnel ring.
for side in (-1,1):
    prev=None
    for k,offset in enumerate([0,.42,1,1.18,2.4,3.25,3.48,5,6.2,8.5,11,14,17]):
        row=[]
        for i,(dx,z) in enumerate([(r,0),(.74*r,.46*h),(.32*r,.8*h),(0,h)]):
            shift=offset*(1-i/3) if side>0 else min(offset,5)*(1-i/3)
            row.append((cx+side*(dx+shift),0 if not k or i==3 else u(-.55,.17),z+offset*i/3))
        if prev:strip(prev,row,rocks)
        prev=row
    for _ in range(24):
        x=u(r+.55,8)*side
        stone((x,.1,u(0,.45)),(u(.4,.95),u(.3,1.3),u(.3,1.2)),rng.choice(rocks))
line([(0,-.024,h),(.14,-.025,h+.48),(-.07,-.025,h+1.3),(.18,-.025,h+2.3),(.12,-.025,h+4)],.038,chalk,'Quartz vein')
group('03 • Passage')
prev=None
route=trail+[[x,y,0] for y,x,r,h in sections[1:]]
for y,x,r,h in sections:
    f=.74 if y<8 else .98
    row=[(x+r*dx,y,h*dz) for dx,dz in [(-1,0),(-f,.46),(-.32,.8),(0,1),(.32,.8),(f,.46),(1,0)]]
    if prev:
        strip(prev,row,cave)
        panel([prev[0],prev[-1],row[-1],row[0]],cave[3],'Floor')
    prev=row
    if y>0:
        for side in [-1,1]:
            for _ in range(12):
                t=u(.08,.53)
                stone((x+side*(r-.34),y+u(-1,1),t*.24),(t,t*1.52,t*.73),rng.choice(cave))
mesh('Back',row,[tuple(range(7))],cave[0])
group('04 • Painted wall')
X,Y,Z=cfg['mural_center']
panel([(X,Y-2.94,0),(X,Y+2.94,0),(X,Y+2.94,3.38),(X,Y-2.94,3.38)],sand,'Painting surface')
for z in [.04,3.36]:
    for j in range(-4,5):
        stone((X-.12,Y+.7*j,z),(.31,.72,u(.12,.25)),rng.choice(cave))
def stroke(coords,width,m=ink):
    line([(X-.045,Y-a,Z+b) for a,b in coords],width,m,'Pigment')
def figure(y,z,k,adult):
    def path(p,w):stroke([(y+x*k,z+h*k) for x,h in p],k*w)
    stone((X-.054,Y-y,Z+z+1.74*k),(.024,.126*k,.16*k),ink,'Head')
    path([(0,1.62),(.12,1.38),(.26,.84)],.115)
    for j in [-1,1]:
        path([(.24,.91),(.22+j*.15,.46),(.22+j*.28,0)],.059)
    path([(.12,1.42),(.41,1),(.49,.65)],.046)
    if adult:
        path([(.08,1.42),(-.28,.94),(-.78,.76)],.054)
        path([(-.7,.75),(-.88,.74),(-.99,.8)],.039)
        for j in range(4):path([(0,1.85),(.33+j*.055,1.67),(.58+j*.07,1.23)],.022)
    else:path([(.04,1.43),(-.15,1),(-.14,.62)],.044)
figure(.56,-1.18,1.22,True)
figure(-1.67,-1.18,.74,False)
figure(-.97,-1.18,.62,False)
for i in range(3):stone((X-.06,Y-.16-.41*i,Z+1.28),(.026,.089,.09),chalk,'Stars')
group('05 • Light')
s.world=bpy.data.worlds.new('Dusk')
s.world.use_nodes=True
nodes=s.world.node_tree.nodes
links=s.world.node_tree.links
bg=nodes.get('Background')
tex=nodes.new('ShaderNodeTexCoord')
sep=nodes.new('ShaderNodeSeparateXYZ')
ramp=nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color=(1,.36,.14,1)
ramp.color_ramp.elements[1].position=.32
ramp.color_ramp.elements[1].color=(.12,.15,.39,1)
links.new(tex.outputs['Normal'],sep.inputs[0])
links.new(sep.outputs['Z'],ramp.inputs[0])
links.new(ramp.outputs[0],bg.inputs[0])
bg.inputs[1].default_value=.48
def lamp(name,kind,pos,energy,c):
    d=bpy.data.lights.new(name,kind)
    d.energy=energy
    d.color=c
    o=obj(name,d)
    o.location=pos
    return o
sun=lamp('Setting sun','SUN',(0,0,10),4.3,(1,.63,.37))
sun.rotation_euler=Vector((.92,.51,-.42)).to_track_quat('-Z','Y').to_euler()
sun.data.angle=.13
for i,(x,y,z,e,c) in enumerate(cfg['lights_xyz_watts_rgb']):
    lamp('Pool %d'%i,'POINT',(x,y,z),e,c).data.shadow_soft_size=.84

# Rebuild the minimum MICA FK skeleton from rest coordinates, in parent order.
cast=doc['world']['cast']
actors={a['id']:a for a in cast['actors']}
scene=s
skeleton=bpy.data.armatures.new('FK')
tmp=bpy.data.objects.new('Rest',skeleton)
s.collection.objects.link(tmp)
bpy.context.view_layer.objects.active=tmp
tmp.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,values in doc['world']['skeleton'].items():
    bone=skeleton.edit_bones.new(name)
    bone.head=values['head']
    bone.tail=values['tail']
    bone.align_roll(V(values['z_axis']))
    if values['parent']:
        bone.parent=skeleton.edit_bones[values['parent']]
bpy.ops.object.mode_set(mode='OBJECT')
bpy.data.objects.remove(tmp,do_unlink=True)

def material(name, color, glow=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    if glow:
        m.use_nodes = True
        nodes = m.node_tree.nodes
        em = nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = (*color, 1)
        em.inputs[1].default_value = glow
        m.node_tree.links.new(em.outputs[0], nodes.get("Material Output").inputs[0])
    return m


skin = material("Ochre", (.52,.205,.087))
hair = material("Black", (.025,.014,.012))
cloth = material("Sand", (.68,.43,.21))
leather = material("Leather", (.24,.096,.044))
red = material("Mantle", (.52,.047,.018))
blue = material("Tunic", (.013,.15,.21))
gold = material("Headband", (.97,.49,.056))
mist = material("Mist", (.024,.42,.47), 1.45)
silver = material("Moon", (.49,.97,.94), 1.85)
fire = material("Fire", (1,.26,.016), 6)


def build_actor(a):
    name = a["id"]
    ghost = name == "spirit"
    elder = name == "elder"
    col = bpy.data.collections.new("Cast • "+name)
    scene.collection.children.link(col)
    rig = bpy.data.objects.new(name, skeleton.copy())
    col.objects.link(rig)
    rig.show_in_front = False
    rig.data.display_type = 'STICK'
    rig["reference"] = "refs/"+name+".png"
    bones = rig.data.bones
    bpy.context.view_layer.update()

    def shape(bone, pos, size, mat, rotation=None, tag="body", taper=None):
        data = bpy.data.meshes.new(name+"."+tag+"."+bone)
        bm = bmesh.new()
        if taper is None:
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1)
        else:
            bmesh.ops.create_cone(bm, segments=16, radius1=1, radius2=taper, depth=2, cap_ends=True)
        bm.to_mesh(data)
        bm.free()
        o = bpy.data.objects.new(data.name, data)
        col.objects.link(o)
        o.data.materials.append(mat)
        o.parent = rig
        o.parent_type = "BONE"
        o.parent_bone = bone
        rest = bones[bone]
        parent = rest.matrix_local @ Matrix.Translation((0,rest.length,0))
        o.matrix_parent_inverse = parent.inverted()
        o.location = pos
        if rotation:
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = rotation
        o.scale = size
        return o

    def segment(bone, radius, mat):
        b = bones[bone]
        vec = b.tail_local-b.head_local
        shape(bone, (b.head_local+b.tail_local)/2, (radius,radius,vec.length*.61),
              mat,vec.to_track_quat('Z','Y'))

    robe = mist if ghost else red if elder else blue
    face = silver if ghost else skin
    shape("chest",(0,0,1.27),(.238,.145,.238),robe)
    shape("spine",(0,0,1.065),(.191,.132,.221),mist if ghost else cloth if elder else blue)
    shape("pelvis",(0,0,.926),(.22,.157,.136),robe,taper=.8)
    shape("spine",(0,0,1.02),(.19,.141,.034),silver if ghost else leather,taper=1)
    segment("neck",.074,face)
    shape("head",(0,-.035,1.64),(.106,.112,.145),face)
    shape("head",(0,-.142,1.63),(.022,.026,.038),face)
    shape("head",(0,.015,1.714),(.119,.134,.108),silver if ghost else hair)
    shape("head",(0,.089,1.56 if elder else 1.63),(.11,.075,.25 if elder or ghost else .13),silver if ghost else hair)
    if not elder and not ghost:
        shape("head",(0,-.006,1.7),(.12,.147,.024),gold,taper=1)
    if ghost:
        shape("pelvis",(0,0,.55),(.32,.225,.395),mist,taper=.61)
        for i in range(4):
            shape("pelvis",(0,0,.14-i*.049),(.28-i*.05,.16,.032),mist)
    for side,k in [(".L",1),(".R",-1)]:
        shape("head",(k*.045,-.136,1.662),(.014,.012,.008),mist if ghost else hair)
        segment("upper_arm"+side,.072,robe if elder or ghost else skin)
        segment("forearm"+side,.057,face)
        segment("hand"+side,.054,face)
        if not ghost:
            segment("thigh"+side,.099,leather)
            segment("shin"+side,.071,cloth)
            shape("foot"+side,(.16*k,-.071,.067),(.077,.151,.067),leather)
    if a.get("torch"):
        bone = a["torch"]
        grip = bones[bone].tail_local.copy()
        grip.z += .04
        # Torch is vertical in the posed grip. Transform shaft back to bind space.
        rig["has_torch"] = True

    def aim(bone, direction):
        p = rig.pose.bones[bone]
        bpy.context.view_layer.update()
        m = p.matrix.copy()
        q = (m.to_3x3() @ V((0,1,0))).rotation_difference(V(direction).normalized())
        p.matrix = Matrix.LocRotScale(m.translation,q @ m.to_quaternion(),None)

    for side,k in [(".L",1),(".R",-1)]:
        aim("upper_arm"+side,(.17*k,-.12,-1))
        aim("forearm"+side,(-.08*k,-.24,-1))
    if a["gesture"] == "hold":
        aim("upper_arm.R",(-.6,-.5,-1))
        aim("forearm.R",(-.23,-1,.97))
        aim("hand.R",(0,-1,.25))
    elif a["gesture"] == "offer":
        aim("upper_arm.R",(-.25,-1,-.7))
        aim("forearm.R",(.16,-1,.22))
        aim("hand.R",(0,-1,.3))
    elif a["gesture"] != "rest":
        raise ValueError(a["gesture"])
    bpy.context.view_layer.update()
    if a.get("torch"):
        q = (rig.pose.bones[bone].matrix @ bones[bone].matrix_local.inverted()).to_quaternion().inverted()
        def torch(h, size, mat, taper):
            return shape(bone,grip+q @ V((0,0,h)),size,mat,q,"torch",taper)
        torch(.145,(.019,.019,.305),leather,1.3)
        torch(.425,(.046,.046,.098),hair,1.35)
        torch(.63,(.066,.066,.135),fire,.04)
        lamp = bpy.data.lights.new("Torch glow","POINT")
        lamp.energy = 62
        lamp.color = (1,.36,.065)
        lamp.shadow_soft_size = .23
        light = bpy.data.objects.new("Torch glow",lamp)
        col.objects.link(light)
        light.parent = rig
        light.parent_type = "BONE"
        light.parent_bone = bone
        light.matrix_parent_inverse = (bones[bone].matrix_local @ Matrix.Translation((0,bones[bone].length,0))).inverted()
        light.location = grip+q @ V((0,0,.71))
    rig.location = a["xyz"]
    delta = V(actors[a["target"]]["xyz"])-rig.location
    delta.z = 0
    rig.rotation_euler = delta.to_track_quat('-Y','Z').to_euler()
    rig.scale = (a["height"]/1.82,)*3
    return rig


rigs = [build_actor(actors[n]) for n in ('elder', 'younger', 'spirit')]

bpy.context.view_layer.update()
cfg = dict(doc['blocking'],frames=doc['frames'])
s.frame_start,s.frame_end=1,cfg['frames']
actors=rigs
B=rigs[0].data.bones
# MICA leg solver and gait equations. Only the functions used in this film.
def clip(x):return max(0,min(1,x))
def smooth(x):
    x=clip(x);return x*x*(3-2*x)
def X(a):return Q((1,0,0),radians(a))
def Y(a):return Q((0,1,0),radians(a))
def Z(a):return Q((0,0,1),radians(a))
rest={b.name:b.matrix_local.to_quaternion() for b in B}
sides=[(1,'.L'),(-1,'.R')]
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


params = cfg['gait'].copy()
def event(name,t):
    a,b=cfg['events'][name]
    return smooth((t-a)/(b-a))

def key(ob,frame,**values):
    for prop,value in values.items():
        setattr(ob,prop,value)
        ob.keyframe_insert(data_path=prop,frame=frame)

def travel(t):
    for path in cfg['walks']:
        a,b=path['range']
        if t<=b:
            break
    k=clip((t-a)/(b-a))
    pos=V(path['from']).lerp(V(path['to']),k)
    yaw=path['yaw'][0]+(path['yaw'][1]-path['yaw'][0])*smooth(k)
    move=min(smooth((t-a)/5),smooth((b-t)/5))
    return pos,yaw,move,(pos-V(path['from'])).length,path['stride']

for idx,rig in enumerate(actors[:2]):
    scale=rig.scale.x
    end=rig.location.copy()
    facing=rig.rotation_euler.z
    pose=rig.pose.bones
    restpose={p.name:p.matrix_basis.to_quaternion() for p in pose}
    for t in range(cfg["frames"]):
        frame=t+1
        pos,yaw,weight,dist,stride=travel(t)
        if t<cfg['cut_to_cast_frame']:
            pos+=V((*cfg['walk_offsets_xy'][rig.name],0))
            pos.z=min(0,pos.y*cfg['slope'])
            angle=radians(yaw)
        else:
            pos=end
            angle=facing
            weight=0
        key(rig,frame,location=pos,rotation_euler=(0,0,angle))
        step=stride*(.92 if idx else 1)
        params.update(stride=step*100/scale,phase=100*idx)
        loc,rot=gait_pose(params,dist/(2*step))
        key(pose['root'],frame,location=loc*weight)
        for name,q in rot.items():
            if name=='root':continue
            if not idx and name in ('upper_arm.R','forearm.R','hand.R','clavicle.R'):
                q=restpose[name]
            value=restpose[name].slerp(q,weight)
            if name=='head':
                turn=(event('look',t)-smooth((t-146)/13))*57 if idx else 0
                look=(smooth((t-246-idx*7)/23)*12 + 6*sin(t*.24)*smooth((t-288)/6)*(1-smooth((t-306)/10)))
                value=value @ local('head',Z(-turn)@X(-look))
            key(pose[name],frame,rotation_quaternion=value)

sp=actors[-1]
# The apparition has already arrived when the declarative hand gesture starts.
if 'appear' not in requested_fx:
    if any(x['id']=='SH09' for x in selected):
        origin = sp.location.copy()
        for t in range(cfg['events']['appear'][1], cfg['frames']):
            dz = .048*sin((t-cfg['events']['appear'][0])*.082)
            key(sp,t+1,location=origin+V((0,0,dz)))
    else:
        sp.scale = (.00001,)*3
for name in ['upper_arm.R','forearm.R','hand.R']:
    bone=sp.pose.bones[name]
    offered=bone.matrix_basis.to_quaternion()
    for t in range(cfg["frames"]):
        key(bone,t+1,rotation_quaternion=Q().slerp(offered,event('offer',t)))
flame=next(o for o in s.objects if o.type=='MESH' and o.data.materials[0].name=='Fire')
initial=flame.scale.copy()
light=s.objects['Torch glow'].data
for t in range(cfg['frames']):
    strength=event('ignite',t)*(1+.09*sin(2*t)+.05*sin(t*.56))
    key(flame,t+1,scale=initial*max(.00001,strength))
    key(light,t+1,energy=98*strength)
    key(s.objects['Pool 2'].data,t+1,energy=40+460*smooth((t-cfg['cut_to_cast_frame']+1)/25))
if requested_fx:
    # Only the fixed local module can run. JSON paths never become executable code.
    from runpy import run_path
    run_path(str(root/'blender/effects.py'))['apply'](
        requested_fx,s,sp,cfg,event,key,flame,initial,light,smooth)

# Cameras and all output ranges come from the shooting script.
cameras={}
for shot in selected:
    bl=shot['production']['blender']
    spec=shot['camera']
    label=bl['camera']
    cam=bpy.data.objects.new(label,bpy.data.cameras.new(label))
    s.collection.objects.link(cam)
    cam.data.lens=spec['lens_mm']
    cam.data.clip_start=.03
    for pose in spec['poses']:
        q=(V(pose['aim'])-V(pose['xyz'])).to_track_quat('-Z','Y')
        key(cam,pose['frame']+1,location=pose['xyz'],rotation_euler=q.to_euler())
    cameras[shot['id']]=cam
for action in bpy.data.actions:
    curves=getattr(action,'fcurves',None)
    if curves is None:
        curves=[c for layer in action.layers for strip in layer.strips
                for bag in strip.channelbags for c in bag.fcurves]
    for curve in curves:
        for pt in curve.keyframe_points:
            pt.interpolation='LINEAR'

# Linear, camera-space depth. Map a fixed interval for the entire shot.
depth=bpy.data.materials.new('Depth pass')
depth.use_nodes=True
nodes=depth.node_tree.nodes
link=depth.node_tree.links.new
data=nodes.new('ShaderNodeCameraData')
remap=nodes.new('ShaderNodeMapRange')
remap.clamp=True
remap.inputs[3].default_value=1
remap.inputs[4].default_value=0
emit=nodes.new('ShaderNodeEmission')
link(data.outputs['View Z Depth'],remap.inputs[0])
link(remap.outputs[0],emit.inputs[0])
link(emit.outputs[0],nodes.get('Material Output').inputs[0])
sky=s.world
black=bpy.data.worlds.new('Infinity')
black.color=(0,0,0)
s.render.image_settings.color_depth='8'
s.render.use_persistent_data=True
for shot in selected:
    bl=shot['production']['blender']
    z=bl['output']=='depth'
    s.camera=cameras[shot['id']]
    s.world=black if z else sky
    bpy.context.view_layer.material_override=depth if z else None
    s.view_settings.look='None'
    s.view_settings.view_transform='Raw' if z else 'AgX'
    if not z:
        s.view_settings.look='AgX - Medium High Contrast'
    s.render.image_settings.color_mode='BW' if z else 'RGB'
    s.cycles.samples=1 if z else 24
    if z:
        remap.inputs[1].default_value,remap.inputs[2].default_value=bl['depth_m']
    a,b=bl['frame_start'],bl['frame_end']
    frames=range(a,b+1) if args.render else [(a+b)//2] if args.sample else [a,b]
    for frame in frames:
        s.frame_set(frame)
        if args.render or args.sample:
            path=root/(bl['sequence']%frame)
            path.parent.mkdir(parents=True,exist_ok=True)
            s.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
    print('OK',shot['id'],bl['form'],bl['output'],a,b,flush=True)
