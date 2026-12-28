"""CHAR_WAITER_01. One skinned mesh in MICA bind coordinates, no external textures."""
import random

def waiter_material(name, rgb, fabric=True):
    mat=bpy.data.materials.new('Waiter / '+name)
    mat.diffuse_color=(*rgb,1)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    shader=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value=(*rgb,1)
    shader.inputs['Roughness'].default_value=.74 if fabric else .26
    if name=='brass':shader.inputs['Metallic'].default_value=.75
    if not fabric:return mat
    def node(id):return nodes.new('ShaderNode'+id)
    coord=node('TexCoord').outputs['Generated']
    noise=node('TexNoise')
    noise.inputs['Scale'].default_value=245
    noise.inputs['Detail'].default_value=2
    link(coord,noise.inputs['Vector'])
    bump=node('Bump')
    bump.inputs['Strength'].default_value=.55
    bump.inputs['Distance'].default_value=.003
    link(noise.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs[0],shader.inputs['Normal'])
    mix=node('MixRGB')
    for i,scale in [(1,.28),(2,1.67)]:
        mix.inputs[i].default_value=(*(v*scale for v in rgb),1)
    link(noise.outputs[0],mix.inputs[0])
    color=mix.outputs[0]
    if name in ('plaid','rust','towel'):
        axes=node('SeparateXYZ')
        link(coord,axes.inputs[0])
        for axis,frequency in ([(0,85),(2,118)] if name=='plaid' else [(0,500)] if name=='rust' else [(2,90)]):
            value=axes.outputs[axis]
            for op,n in [('MULTIPLY',frequency),('SINE',0),('GREATER_THAN',.98 if name!='rust' else .65)]:
                mathnode=node('Math')
                mathnode.operation=op
                link(value,mathnode.inputs[0])
                mathnode.inputs[1].default_value=n
                value=mathnode.outputs[0]
            stripe=node('MixRGB')
            link(value,stripe.inputs[0])
            link(color,stripe.inputs[1])
            stripe.inputs[2].default_value=(.29,.12,.045,1) if name!='towel' else (.42,.025,.02,1)
            color=stripe.outputs[0]
    link(color,shader.inputs['Base Color'])
    return mat


def make_waiter(rig):
    rng=random.Random(2040)
    palette=dict(skin=(.68,.325,.165),blush=(.61,.179,.095),nose=(.62,.149,.064),
        cream=(.94,.735,.46),wool=(.77,.504,.252),linen=(.63,.381,.188),
        shirt=(.92,.718,.471),pine=(.015,.046,.032),rust=(.21,.038,.012),
        wine=(.186,.005,.015),plaid=(.055,.029,.022),leather=(.092,.032,.015),
        ink=(.013,.005,.003),iris=(.13,.049,.014),white=(1,.94,.82),brass=(.84,.426,.095),
        blue=(.077,.235,.442),patch=(.32,.124,.032),towel=(.9,.67,.405))
    verts,faces,slots,weights=[],[],[],{}
    colors=list(palette)
    def surface(rows,cols,fn,mat,bone,closed=True):
        start=len(verts)
        for i in range(rows+1):
            for j in range(cols):
                p=fn(i/rows,j/(cols if closed else cols-1))
                group=bone(p) if callable(bone) else bone
                for key,w in (group.items() if isinstance(group,dict) else [(group,1)]):
                    if w>0:weights.setdefault((key,round(w,3)),[]).append(len(verts))
                verts.append(tuple(p))
                if i and (closed or j<cols-1):
                    a=start+i*cols+j
                    b=start+i*cols+(j+1)%cols
                    faces.append((a-cols,b-cols,b,a))
                    slots.append(colors.index(mat(i/rows,j/cols) if callable(mat) else mat))
    def ball(p,r,c,b='head',tilt=0,n=16,axis=None):
        p=V(p)
        q=axis.to_track_quat('Z','Y') if axis else Q((0,1,0),tilt)
        def point(t,u):
            a=(t-.5)*3.1415
            return p+q@V((r[0]*cos(a)*cos(2*pi*u),r[1]*cos(a)*sin(2*pi*u),r[2]*sin(a)))
        surface(n//2,n,point,c,b)
    def link(a,b,r,c,bone='head',n=10):
        a,b=V(a),V(b)
        ball((a+b)/2,(r,r,(a-b).length/2+r*.68),c,bone,n=n,axis=b-a)
    def cord(fn,r,c,b='head',count=20):
        pts=[V(fn(i/count)) for i in range(count+1)]
        def point(t,u):
            i=round(t*count)
            tangent=pts[min(count,i+1)]-pts[max(i-1,0)]
            return pts[i]+tangent.to_track_quat('Z','Y')@V((r*cos(2*pi*u),r*sin(2*pi*u),0))
        surface(count,8,point,c,b)
    def torso(p):
        if p[2]<.86:
            hem=smooth((.86-p[2])/.29)*(.35+.48*clip((.18-p[1])/.28))
            left=smooth((p[0]+.115)/.23)
            return {'pelvis':1-hem,'thigh.L':hem*left,'thigh.R':hem*(1-left)}
        a=clip((p[2]-.91)/.21)
        b=clip((p[2]-1.12)/.19)
        return {'pelvis':1-a,'spine':a-b,'chest':b}
    # Waistcoat, contrasting panels, canvas apron and stitched pocket.
    profile=[(.47,.36,.255),(.59,.38,.276),(.76,.40,.30),(.9,.398,.31),
             (1.03,.37,.30),(1.22,.317,.252),(1.36,.28,.191),(1.43,.194,.153),(1.48,.08,.08)]
    def shell(z,a,d=0):
        for (z0,w,h),(z1,w1,h1) in zip(profile,profile[1:]):
            if z<=z1:break
        t=clip((z-z0)/(z1-z0))
        return ((w+t*(w1-w)+d)*sin(a),-(h+t*(h1-h)+d)*cos(a)-.026,z)
    surface(44,64,lambda t,u:shell(.67+.81*t,2*pi*u),
        lambda t,u:'plaid' if t<.22 else 'rust' if u<.5 else 'pine',torso)
    def panel(z,h,angle,width,d,c,b=torso):
        surface(14,32,lambda t,u:shell(z+h*t,angle+width*(u-.5),d),c,b,False)
    panel(.47,.39,0,3.3,.029,'linen')
    panel(.812,.047,0,2*pi,.037,'cream')
    panel(.526,.192,.32,.61,.044,'towel')
    for i in range(12):
        a=.031+.05*i
        for z in (.536,.71):link(shell(z,a,.047),shell(z,a+.026,.047),.003,'leather',torso)
    for j in (-1,1):
        panel(.84,.248,.93*j,1.03,.023,'patch' if j<0 else 'plaid')
        panel(.881,.133,.94*j,.54,.036,'leather')
        for i in range(13):
            a=.42+i*.08
            link(shell(1.071,a*j,.027),shell(1.1,(a+.025)*j,.028),.004,'wool',torso)
        ball(shell(.981,.94*j,.052),(.031,.031,.031),'brass',torso)
    for i,c in enumerate(('wine','cream','patch','blue','brass')):
        z=.906+i*.102
        x,y,_=shell(z,0,.027)
        ball((0,y,z),(.052,.025,.052),'brass',torso,n=24)
        ball((0,y-.011,z),(.044,.023,.044),c,torso,n=24)
        for j in (-1,1):ball((.012*j,y-.034,z),(.005,.004,.005),'ink',torso,n=8)
    for j in (-1,1):
        ball((j*.109,-.147,1.408),(.106,.045,.066),'shirt','chest',-.38*j)
        ball((j*.072,-.215,1.405),(.077,.046,.063),'wine','chest',-.22*j,n=24)
        ball((j*.066,-.254,1.404),(.042,.008,.011),'rust','chest',-.22*j)
    ball((0,-.238,1.405),(.047,.043,.049),'wine','chest')
    ball((0,0,1.462),(.139,.134,.117),'shirt','neck')
    for i in range(4):
        ball((-.361+i*.025,-.17-i*.024,.665),(.05,.043,.213),'towel',torso,.21)
    # Face, cheeks, glass eyes, curled moustache and individual wool locks.
    ball((0,0,1.662),(.223,.203,.222),'skin',n=48)
    ball((0,-.045,1.571),(.211,.186,.128),'skin',n=36)
    cord(lambda t:((t-.5)*.206,-.243+.029*(2*t-1)**2,1.536+.026*(2*t-1)**2),.009,'leather')
    for j in (-1,1):
        ball((j*.213,0,1.623),(.064,.045,.075),'skin')
        ball((j*.228,-.039,1.624),(.033,.013,.042),'blush')
        ball((j*.132,-.144,1.613),(.088,.066,.073),'blush',n=24)
        ball((j*.077,-.183,1.699),(.051,.034,.046),'blush',n=24)
        ball((j*.077,-.192,1.699),(.043,.031,.037),'white',n=24)
        ball((j*.072,-.218,1.698),(.028,.012,.03),'iris',n=24)
        ball((j*.072,-.228,1.699),(.018,.008,.022),'ink')
        ball((j*.072-.007,-.235,1.71),(.006,)*3,'white')
        for k in range(5):
            cord(lambda t:(j*(.031+.113*t),-.204+.073*t+.003*k,1.762+.025*sin(pi*t)-.029*t+.006*k),.012,'cream')
        for k in range(9):
            cord(lambda t:(j*(.005+.186*t),-.252-.02*sin(pi*t)+.075*t**3-.002*k,
                           1.612-.037*sin(pi*t)+.035*t**5+.007*(k-4)*sin(pi*(.2+.8*t))),
                 .013 if k<8 else .007,'cream' if k%4 else 'wool')
    ball((0,-.216,1.665),(.052,.054,.068),'blush',n=24)
    ball((0,-.258,1.645),(.073,.067,.057),'nose',n=32)
    for i in range(18):
        a=i*.124
        link((0,-.205*sin(a),1.662+.224*cos(a)),(0,-.205*sin(a+.064),1.662+.224*cos(a+.064)),.0024,'wool')
    for i in range(72):
        a=rng.uniform(1.12,2*pi-1.12)
        z=rng.uniform(1.621,1.793)
        r=rng.uniform(.197,.259)
        p=V((r*sin(a),-r*cos(a),z-.025))
        ball(p,(.061,.053,.059),'cream' if i%4 else 'wool',n=12)
        cord(lambda t:p+V((.063*sin(11*t+a),-.066*cos(11*t+a),.051*cos(8*t))),.012,'cream',count=14)
    for j,s in sides:
        # Breeches, rolled cuffs, stitched soles and laces.
        thigh,shin,shoe='thigh'+s,'shin'+s,'foot'+s
        ball((.158*j,0,.68),(.158,.166,.322),'plaid',thigh,n=28)
        ball((.169*j,-.011,.37),(.139,.141,.265),'plaid',shin,n=24)
        ball((.166*j,0,.204),(.134,.134,.068),'plaid',shin)
        ball((.16*j,-.064,.098),(.138,.204,.094),'leather',shoe,n=28)
        ball((.16*j,-.126,.083),(.148,.166,.079),'leather',shoe,n=28)
        ball((.16*j,-.082,.037),(.15,.217,.036),'ink',shoe,n=32)
        for i in range(18):
            a=i*pi/18-pi/2
            link((.16*j+.144*sin(a),-.118-.173*cos(a),.053),
                 (.16*j+.144*sin(a+.05),-.118-.173*cos(a+.05),.065),.0033,'wool',shoe)
        for i in range(3):
            cord(lambda t:(.16*j+.122*(t-.5),-.107-.029*i,.192-.009*i-.019*(2*t-1)**2),.007,'patch',shoe)
        arm,fore,hand='upper_arm'+s,'forearm'+s,'hand'+s
        ball((.279*j,0,1.34),(.129,.121,.109),'shirt','chest')
        ball((.288*j,-.01,1.241),(.124,.13,.211),'shirt',arm,-.49*j,n=24)
        ball((.35*j,-.02,1.123),(.12,.127,.072),'cream',arm,-.47*j,n=24)
        ball((.381*j,-.135,1.132),(.028,.019,.028),'brass',arm)
        ball((.431*j,-.051,.991),(.079,.078,.166),'skin',fore,-.44*j,n=24)
        ball((.504*j,-.076,.817),(.079,.048,.093),'skin',hand,-.35*j,n=20)
        for digit in ('thumb','index','middle','ring','little'):
            for k in range(1,4):
                name=digit+'.0'+str(k)+s
                bone=B[name]
                link(bone.head_local,bone.tail_local,.022 if digit=='thumb' else .0165,'skin',name,12)
    mesh=bpy.data.meshes.new('Waiter • patchwork')
    mesh.from_pydata(verts,[],faces)
    for c,rgb in palette.items():mesh.materials.append(waiter_material(c,rgb,c not in ('iris','ink','white','brass','blue')))
    mesh.polygons.foreach_set('material_index',slots)
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.update()
    ob=bpy.data.objects.new('CHAR_WAITER_01',mesh)
    ob['mica_waiter']=True
    ob.parent=rig
    for (name,w),indices in weights.items():
        group=ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
        group.add(indices,w,'REPLACE')
    mod=ob.modifiers.new('MICA','ARMATURE')
    mod.object=rig
    mod.use_deform_preserve_volume=True
    return ob


def green_studio(scene):
    if not scene.world or not scene.world.get('mica_green'):
        world=bpy.data.worlds.new('MICA • Forest')
        world['mica_green']=True
        world.color=(.009,.058,.035)
        world.use_nodes=True
        nodes=world.node_tree.nodes
        link=world.node_tree.links.new
        bg=next(n for n in nodes if n.type=='BACKGROUND')
        mix=nodes.new('ShaderNodeMixRGB')
        mix.inputs[1].default_value=(.53,.49,.45,1)
        mix.inputs[2].default_value=(*world.color,1)
        link(nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0])
        link(mix.outputs[0],bg.inputs['Color'])
        scene.world=world
    for obj in scene.objects:
        if obj.type=='MESH' and not obj.parent and obj.active_material and obj.active_material.name=='Mist':
            mat=bpy.data.materials.new('MICA • Green')
            mat.diffuse_color=(.009,.056,.032,1)
            obj.material_slots[0].link='OBJECT'
            obj.material_slots[0].material=mat
    if not bpy.app.background:
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':
                shade=area.spaces.active.shading
                shade.background_type='WORLD'
                shade.color_type='MATERIAL'


def character():
    return R.get('mica_character','mica')


def set_character(name):
    if name not in ('mica','waiter'):raise ValueError('Expected mica or waiter')
    template=next((o for o in R.children if o.get('mica_waiter')),None)
    if name=='waiter' and template is None:
        template=make_waiter(R)
        source_scene.collection.objects.link(template)
    for scene,rig in [(source_scene,R)]+[(S,o) for o in S.objects if S!=source_scene and 'actor_id' in o]:
        if rig!=R and name=='waiter' and not any(o.get('mica_waiter') for o in rig.children):
            copy=template.copy()
            copy.parent=rig
            copy.modifiers['MICA'].object=rig
            copy['mica_temp']=True
            scene.collection.objects.link(copy)
        for obj in rig.children:
            if obj.type!='MESH':continue
            if obj.get('mica_waiter'):
                obj.hide_render=obj.hide_viewport=name!='waiter'
            elif name=='waiter':
                if 'mica_visibility' not in obj:obj['mica_visibility']=[int(obj.hide_render),int(obj.hide_viewport)]
                obj.hide_render=obj.hide_viewport=True
            elif 'mica_visibility' in obj:
                obj.hide_render,obj.hide_viewport=map(bool,obj['mica_visibility'])
                del obj['mica_visibility']
    R['mica_character']=name
    waiter_shoulders(R)
    if S!=source_scene:
        for o in S.objects:
            if 'actor_id' in o:waiter_shoulders(o,o.get('contact_sides',''))
    bpy.context.view_layer.update()


def waiter_shoulders(rig,contacts=()):
    # Translate in parent rest space. Keep the exact IK solution on prop hands.
    for j,s in sides:
        name='clavicle'+s
        active=character()=='waiter' and s[-1] not in contacts
        rig.pose.bones[name].location=rest[name].inverted()@V((.138*j if active else 0,0,0))
