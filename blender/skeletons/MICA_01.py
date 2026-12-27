"""MICA 01 / Blender 4.3. Run in a new Blender file. Units: meters. Forward: -Y."""
import bpy,math,sys,os
from mathutils import Vector as V, Quaternion as Q
from math import sin,cos,pi,radians as rad
C=bpy.context
s=bpy.data.scenes.new("MICA 01")
C.window.scene=s
s.render.fps=16
s.frame_start=1;s.frame_end=80
s.render.resolution_x=900;s.render.resolution_y=1100;s.render.resolution_percentage=100
s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=False
s.world=bpy.data.worlds.new("Atelier");s.world.color=(.46,.54,.66)
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
def material(name,c,metal=0,rough=.34,glow=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.metallic=metal;m.roughness=rough
 if glow:
  m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
  p.inputs['Base Color'].default_value=(*c,1);p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=glow
 return m
white=material('Porcelain',(.82,.86,.86),.18)
dark=material('Carbon',(.024,.045,.07),.5)
steel=material('Titanium',(.145,.219,.267),.72)
orange=material('Vermilion',(.97,.13,.026),.25)
glass=material('Obsidian',(.005,.017,.032),.35,.19)
light=material('Cyan',(.025,.87,.99),glow=2.4)
ground=material('Mist',(.21,.27,.34))
geo=bpy.data.collections.new('01  •  Body');s.collection.children.link(geo)
studio=bpy.data.collections.new('02  •  Studio');s.collection.children.link(studio)
bones={};items=[];owner=None
def bone(n,a,b,parent=None):
 global owner
 bones[n]=(V(a),V(b),parent);owner=n
def add(o,m):
 o.data.materials.append(m)
 for c in list(o.users_collection):c.objects.unlink(o)
 (geo if owner else studio).objects.link(o)
 if owner:items.append((o,owner));o.name=owner+' / '+m.name
 for p in o.data.polygons:p.use_smooth=True
 return o
def ball(p,r,m=dark):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,radius=1,location=p)
 o=add(C.object,m);o.scale=r if isinstance(r,tuple) else (r,)*3;return o
def box(p,dim,m,r):
 bpy.ops.mesh.primitive_cube_add(size=1,location=p)
 o=C.object;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);add(o,m)
 be=o.modifiers.new('Radius','BEVEL');be.width=r;be.segments=6
 o.modifiers.new('Normals','WEIGHTED_NORMAL');return o
def tube(a,b,r,m,r2=None):
 a=V(a);b=V(b);v=b-a
 bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=r,radius2=r if r2 is None else r2,depth=v.length,location=(a+b)/2)
 o=add(C.object,m);o.rotation_euler=v.to_track_quat('Z','Y').to_euler()
 be=o.modifiers.new('Edge','BEVEL');be.width=min(.003,r*.15,v.length*.19);be.segments=3
 o.modifiers.new('Normals','WEIGHTED_NORMAL');return o
def shell(a,b,profile,m,ex=.72):
 a=V(a);b=V(b);z=(b-a).normalized();y=V((0,1,0));x=y.cross(z).normalized();y=z.cross(x)
 verts=[];faces=[];N=32
 def pw(t):return math.copysign(abs(t)**ex,t)
 for t,w,d in profile:
  for j in range(N):
   u=2*pi*j/N;verts.append(a.lerp(b,t)+x*w*pw(cos(u))+y*d*pw(sin(u)))
 for j in range(len(profile)-1):
  for k in range(N):
   i=j*N+k;h=j*N+(k+1)%N;faces.append((i,h,h+N,i+N))
 faces+=[tuple(reversed(range(N))),tuple(range(len(verts)-N,len(verts)))]
 mesh=bpy.data.meshes.new('Shell');mesh.from_pydata(verts,[],faces);mesh.update()
 o=bpy.data.objects.new('Plate',mesh);geo.objects.link(o);add(o,m)
 mod=o.modifiers.new('Finish','SUBSURF');mod.levels=1;mod.render_levels=1
def plate(a,b,w,d,w2,d2,m=white,lo=.12,hi=.89):
 shell(a,b,[(lo,w*.84,d*.84),(lo+.015,w,d),(lo+.12,w*1.04,d*1.04),(hi-.11,w2,d2),(hi-.01,w2,d2),(hi,w2*.85,d2*.85)],m)
def hinge(p,r,sign):
 p=V(p);ball(p,r)
 def X(f):return p+V((sign*r*f,0,0))
 tube(X(.55),X(1.08),r*.72,steel);tube(X(1.08),X(1.13),r*.48,orange);tube(X(1.13),X(1.18),r*.26,dark)
bone('root',(0,0,0),(0,0,.14))
bone('pelvis',(0,0,.898),(0,0,1.025),'root')
plate((0,0,.848),(0,0,1.045),.119,.085,.156,.103,white,.04,.94)
box((0,-.097,.973),(.142,.018,.052),dark,.009)
box((0,-.109,.974),(.063,.009,.011),orange,.004)
bone('spine',(0,0,1.025),(0,0,1.19),'pelvis')
ball((0,0,1.116),(.112,.081,.137),dark)
for z in [1.051,1.098,1.145]:
 plate((0,0,z-.021),(0,0,z+.021),.114,.084,.119,.089,steel,.02,.98)
bone('chest',(0,0,1.19),(0,0,1.449),'spine')
shell((0,0,1.155),(0,0,1.47),[(0,.115,.087),(.04,.13,.098),(.29,.166,.116),(.64,.195,.124),(.86,.183,.107),(.96,.135,.085),(1,.076,.064)],white)
box((0,-.118,1.357),(.136,.021,.043),dark,.01)
for j in range(3):box((-.032+.032*j,-.131,1.357),(.022,.006,.011),light if j==0 else steel,.002)
tube((0,-.115,1.27),(0,-.13,1.27),.028,steel);tube((0,-.13,1.27),(0,-.132,1.27),.018,orange)
bone('neck',(0,0,1.449),(0,0,1.538),'chest')
tube((0,0,1.428),(0,0,1.55),.058,dark)
tube((0,0,1.468),(0,0,1.498),.066,orange)
bone('head',(0,0,1.538),(0,0,1.78),'neck')
box((0,-.009,1.65),(.254,.224,.244),white,.085)
box((0,-.097,1.651),(.238,.099,.143),dark,.049)
box((0,-.119,1.652),(.216,.068,.118),glass,.033)
for sign in (-1,1):
 box((sign*.048,-.153,1.656),(.019,.01,.047),light,.005)
 tube((sign*.112,0,1.642),(sign*.14,0,1.642),.056,dark)
 tube((sign*.14,0,1.642),(sign*.147,0,1.642),.043,orange)
 tube((sign*.147,0,1.642),(sign*.151,0,1.642),.025,steel)
box((0,-.119,1.558),(.044,.009,.008),steel,.004)
for sign,side in [(1,'.L'),(-1,'.R')]:
 def P(x,y,z):return V((sign*x,y,z))
 def B(name,a,b,parent):bone(name+side,a,b,parent+side if parent not in ['pelvis','chest'] else parent)
 hip=P(.099,0,.918);knee=P(.139,-.027,.502);ankle=P(.16,0,.112);tip=P(.16,-.104,.054)
 B('thigh',hip,knee,'pelvis');hinge(hip,.076,sign);tube(hip,knee,.051,dark)
 plate(hip,knee,.083,.091,.062,.068,lo=.16,hi=.84)
 B('shin',knee,ankle,'thigh');hinge(knee,.061,sign)
 box(knee+V((0,-.052,0)),(.087,.038,.088),steel,.017)
 tube(knee,ankle,.043,dark);plate(knee,ankle,.069,.076,.047,.052,lo=.16,hi=.84)
 tube(knee.lerp(ankle,.81),knee.lerp(ankle,.87),.052,orange)
 B('foot',ankle,tip,'shin');hinge(ankle,.046,sign)
 box(P(.16,-.013,.059),(.142,.183,.094),white,.039)
 box(P(.16,-.013,.018),(.144,.183,.036),dark,.016)
 for idx,x in enumerate([.121,.199]):
  a=P(x,-.1,.046);b=P(x,-.157,.04);c=P(x,-.225+idx*.012,.037)
  B('toe%d.01'%(idx+1),a,b,'foot');ball(a,.029)
  box((a+b)/2,(.065,.055,.066),steel,.019)
  B('toe%d.02'%(idx+1),b,c,'toe%d.01'%(idx+1));ball(b,.024)
  box((b+c)/2,(.069,(b-c).length,.064),white,.021)
  box(P(x,(c.y+b.y)/2,.011),(.067,(b-c).length,.022),dark,.009)
 shoulder=P(.226,0,1.375);elbow=P(.37,-.023,1.103);wrist=P(.482,-.075,.872)
 B('clavicle',P(.075,0,1.366),shoulder,'chest');tube(P(.15,0,1.37),shoulder,.05,steel)
 B('upper_arm',shoulder,elbow,'clavicle');hinge(shoulder,.071,sign);tube(shoulder,elbow,.036,dark)
 plate(shoulder,elbow,.061,.065,.044,.049,lo=.21,hi=.82)
 tube(shoulder.lerp(elbow,.205),shoulder.lerp(elbow,.277),.064,orange)
 B('forearm',elbow,wrist,'upper_arm');hinge(elbow,.047,sign);tube(elbow,wrist,.032,steel)
 plate(elbow,wrist,.054,.06,.038,.04,lo=.19,hi=.84)
 tube(elbow.lerp(wrist,.83),elbow.lerp(wrist,.9),.041,orange)
 down=P(.34,0,-.94).normalized();out=P(.94,0,.34).normalized()
 palm=wrist+down*.102
 B('hand',wrist,palm,'forearm');ball(wrist,.033)
 plate(wrist,palm,.039,.025,.057,.022,white,.12,1.02)
 for idx,(name,length) in enumerate(zip(['index','middle','ring','little','thumb'],[.096,.106,.097,.08,.079])):
  if idx==4:
   a=wrist+down*.043-out*.038+V((0,-.012,0));direction=(down*.52-out*.83+V((0,-.26,0))).normalized()
  else:
   a=palm+out*((idx-1.5)*.029);direction=(down+out*((idx-1.5)*.117)).normalized()
  parent='hand'
  for j,fraction in enumerate([.43,.32,.25]):
   b=a+direction*length*fraction;seg=name+'.0'+str(j+1)
   B(seg,a,b,parent);ball(a,.0115 if idx!=4 else .013,dark)
   tube(a.lerp(b,.19),a.lerp(b,.90),.0117 if idx!=4 else .013,white if j!=1 else steel,.0102)
   if j==2:ball(b,.0103,white)
   parent=seg;a=b
owner=None
arm=bpy.data.armatures.new('MICA • FK')
rig=bpy.data.objects.new('MICA',arm);s.collection.objects.link(rig)
C.view_layer.objects.active=rig;rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(a,b,parent) in bones.items():
 e=arm.edit_bones.new(name);e.head=a;e.tail=b
 if parent:
  e.parent=arm.edit_bones[parent];e.use_connect=(e.parent.tail-a).length<1e-5
bpy.ops.object.mode_set(mode='OBJECT')
rig.show_in_front=True;arm.display_type='STICK';arm.show_names=False
C.view_layer.update()
for ob,name in items:
 mw=ob.matrix_world.copy();ob.parent=rig;ob.parent_type='BONE';ob.parent_bone=name;ob.matrix_world=mw
def key(name,t,axis,degrees):
 p=rig.pose.bones[name];rot=arm.bones[name].matrix_local.to_quaternion()
 p.rotation_quaternion=rot.inverted()@Q(axis,rad(degrees))@rot
 p.keyframe_insert(data_path='rotation_quaternion',frame=t,group=name)
for t,u,v,h in [(1,0,0,0),(16,-26,-95,0),(24,-30,-127,-12),(32,-30,-127,17),(40,-30,-127,-14),(48,-30,-127,17),(56,-30,-127,-12),(65,-26,-95,0),(80,0,0,0)]:
 for name,angle in [('upper_arm.L',u),('forearm.L',v),('hand.L',h),('head',u*.24)]:key(name,t,(0,1,0),angle)
for t,ang in [(1,0),(17,0),(28,46),(52,46),(70,0),(80,0)]:
 for digit in ['index','middle','ring','little','thumb']:
  for j in range(1,4):key(digit+'.0'+str(j)+'.R',t,(.94,0,-.34),-ang*(.48 if digit=='thumb' else 1))
for t,angle in [(1,0),(26,0),(37,26),(50,0),(80,0)]:
 for digit in ['toe1','toe2']:key(digit+'.01.R',t,(1,0,0),-angle)
rig.animation_data.action.name='01_Wave_FK'
box((0,0,-.05),(200,200,.1),ground,0)
def aim(o,p):o.rotation_euler=(V(p)-o.location).to_track_quat('-Z','Y').to_euler()
for pos,power,size,col in [((-3,-4,5),490,3,(1,.90,.78)),((3,-2,3),245,2,(.7,.87,1)),((1,2,4),600,2,(.9,.96,1))]:
 bpy.ops.object.light_add(type='AREA',location=pos)
 o=C.object;o.data.energy=power;o.data.size=size;o.data.color=col;aim(o,(0,0,1))
bpy.ops.object.camera_add(location=(1.55,-5.8,2.22));cam=C.object;cam.data.type='ORTHO';cam.data.ortho_scale=2.13;aim(cam,(0,0,.908));s.camera=cam
s.frame_set(1);bpy.ops.object.select_all(action='DESELECT');C.view_layer.objects.active=rig;rig.select_set(True)
for area in C.screen.areas:
 if area.type=='VIEW_3D':
  v=area.spaces.active;v.region_3d.view_perspective='CAMERA';v.region_3d.view_camera_zoom=5;v.overlay.show_overlays=False;v.shading.type='SOLID';v.shading.color_type='MATERIAL';v.shading.show_cavity=True;v.shading.show_shadows=True
print('Bones',len(bones),'Pieces',len(items))
if bpy.app.background and '--' in sys.argv and sys.argv[-1]=='build':
 bpy.data.texts.load(os.path.abspath(__file__),internal=True)
 bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)),'MICA_01.blend'),check_existing=True)

