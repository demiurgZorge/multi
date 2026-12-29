"""Run in a fresh background Blender process. Geometry is in metres, Z up."""
from pathlib import Path
import bpy, json, random, math, sys
from mathutils import Vector
from math import pi, sin, cos
root=Path(__file__).resolve().parent
cfg=json.loads((root/'space.json').read_text(encoding='utf-8-sig'))
if not bpy.app.background:
    raise RuntimeError('Use build.cmd in a separate process to protect your open scene')
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.unit_settings.system='METRIC'
s.render.engine='CYCLES'
s.cycles.samples=24
s.cycles.max_bounces=1
s.cycles.use_denoising=False
s.render.resolution_x,s.render.resolution_y=cfg['resolution']
s.render.resolution_percentage=100
s.render.fps=16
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
group('06 • Cameras')
cams=[]
for a in cfg['cameras']:
    cam=obj(a['id'],bpy.data.cameras.new(a['id']))
    cam.data.lens=a['mm']
    cam.location=a['xyz']
    cam.rotation_euler=(Vector(a['aim'])-cam.location).to_track_quat('-Z','Y').to_euler()
    cams.append(cam)
s.camera=cams[0]
group('07 • Path markers')
for i,p in enumerate(route):
    o=obj('Walk_%02d'%i,None)
    o.location=p
    o.empty_display_size=.14
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
errors=[]
for a,b in zip(route,route[1:]):
    for j in range(25):
        p=Vector(a).lerp(Vector(b),(j+.5)/25)
        for offset in (-.8,0,.8):
            pos=p+Vector((offset,0,.08))
            if not s.ray_cast(dg,pos,(0,0,-1),distance=.12)[0]:errors.append(('floor',tuple(pos)))
            hit=s.ray_cast(dg,pos,(0,0,1),distance=2.02)
            if hit[0]:errors.append((hit[4].name,tuple(pos)))
print('CHECK',len(errors),errors[:15],flush=True)
out=root/'output'
out.mkdir(exist_ok=True)
for area in bpy.context.screen.areas if bpy.context.screen else []:
    if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
s.render.filepath='//preview_'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Spirit.blend'),compress=True)
if '--preview' in sys.argv:
    for cam in cams:
        s.camera=cam
        s.render.filepath=str(out/(cam.name+'.png'))
        bpy.ops.render.render(write_still=True)
