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
    # Intersecting warp and weft in undeformed coordinates, stable in motion.
    waves=[]
    for axis,scale in [('X',77),('Z',107)]:
        wave=node('TexWave')
        wave.bands_direction=axis
        wave.inputs['Scale'].default_value=scale
        wave.inputs['Distortion'].default_value=2
        link(coord,wave.inputs['Vector'])
        waves.append(wave.outputs['Fac'])
    weave=node('Math')
    weave.operation='MULTIPLY'
    for i,v in enumerate(waves):link(v,weave.inputs[i])
    noise=node('TexNoise')
    noise.inputs['Scale'].default_value=245
    noise.inputs['Detail'].default_value=2
    link(coord,noise.inputs['Vector'])
    fibre=node('MixRGB')
    fibre.inputs[0].default_value=.33
    link(noise.outputs[0],fibre.inputs[1])
    link(weave.outputs[0],fibre.inputs[2])
    bump=node('Bump')
    bump.inputs['Strength'].default_value=.42
    bump.inputs['Distance'].default_value=.002
    link(fibre.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],shader.inputs['Normal'])
    mix=node('MixRGB')
    for i,scale in [(1,.28),(2,1.67)]:
        mix.inputs[i].default_value=(*(v*scale for v in rgb),1)
    link(fibre.outputs[0],mix.inputs[0])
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
    palette=dict(skin=(.60,.272,.123),blush=(.57,.177,.094),nose=(.62,.149,.064),
        cream=(.96,.79,.54),wool=(.77,.504,.252),linen=(.63,.381,.188),
        shirt=(.92,.718,.471),pine=(.015,.046,.032),rust=(.21,.038,.012),
        wine=(.18,.003,.012),plaid=(.055,.029,.022),leather=(.092,.032,.015),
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
    panel(.526,.192,.32,.61,.044,'linen')
    for i in range(36):
        a=-1.62+.09*i
        link(shell(.483,a,.032),shell(.483,a+.052,.032),.003,'wool',torso)
    for a in (.02,.62):
        for k in range(11):
            z=.53+.017*k
            link(shell(z,a,.047),shell(z+.009,a,.047),.003,'patch',torso)
    for k in range(4):
        a=.393+.044*k
        for d in (-1,1):
            link(shell(.674,a,.048),shell(.705,a+.042*d,.048),.003,'wine',torso)
    for j in (-1,1):
        for i in range(23):
            z=.87+.021*i
            a=j*(.14+.05*sin(9*z))
            link(shell(z,a,.005),shell(z+.006,a+.041*j,.005),.003,'wool',torso)
        for i in range(15):
            a=j*(.67+.036*i)
            link(shell(.895,a,.04),shell(.895,a+.021*j,.04),.0026,'wool',torso)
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
        for j in (-1,1):
            for k in (-1,1):ball((.011*j,y-.034,z+.011*k),(.005,.004,.005),'ink',torso,n=8)
        if i in (3,4):
            for k in range(12):
                a=k*pi/6
                ball((.029*cos(a),y-.029,z+.029*sin(a)),(.005,.004,.006),'white' if i==3 else 'patch',torso,n=8)
    for j in (-1,1):
        ball((j*.109,-.147,1.408),(.106,.045,.066),'shirt','chest',-.38*j)
        # Pleated satin bow, flaring away from its knot.
        def bow(t,u):
            a=2*pi*u
            return (j*(.021+.118*t),-.23+(.019+.025*t)*cos(a)+.009*sin(4*a),1.408+(.026+.05*t)*sin(a))
        surface(16,30,bow,'wine','chest')
        ball((.135*j,-.23,1.408),(.014,.038,.072),'wine','chest')
        ball((j*.066,-.254,1.404),(.042,.004,.005),'rust','chest',-.22*j)
    ball((0,-.238,1.405),(.047,.043,.049),'wine','chest')
    ball((0,0,1.462),(.139,.134,.117),'shirt','neck')
    # Folded ribbon ties and hand-sewn back patch.
    panel(1.112,.196,3.47,.66,.015,'patch')
    for k in range(11):
        a=3.16+.058*k
        for z in (1.112,1.308):
            link(shell(z-.01,a,.019),shell(z+.012,a+.028,.019),.003,'wool',torso)
    for j in (-1,1):
        cord(lambda t:(j*.105*sin(pi*t),.32+.028*sin(pi*t),.842-.076*sin(2*pi*t)),.014,'linen','pelvis')
        cord(lambda t:(j*.064*t,.318+.016*sin(4*t),.842-.186*t),.017,'linen','pelvis')
    for i in range(4):
        ball((-.361+i*.025,-.17-i*.024,.665),(.05,.043,.213),'towel',torso,.21)
    # A sewn face with recessed eyes, eyelid rims and raised cheek patches.
    ball((0,0,1.662),(.226,.203,.222),'skin',n=48)
    ball((0,-.057,1.568),(.212,.178,.133),'skin',n=44)
    def stitches(fn,count,b='head',c='wool',r=.0022):
        for i in range(count):link(fn(i/count),fn((i+.55)/count),r,c,b,8)
    def smile(t):
        v=2*t-1
        return (.102*v,-.234+.024*v*v,1.532+.029*v*v)
    cord(smile,.0065,'ink')
    cord(lambda t:V(smile(t))+V((0,.002,-.009)),.004,'blush')
    for i in range(5):
        link((0,-.214-i*.004,1.458+.013*i),(0,-.217-i*.004,1.465+.013*i),.0024,'patch')
    for j in (-1,1):
        ball((j*.218,-.026,1.615),(.054,.042,.065),'skin')
        ball((j*.23,-.061,1.616),(.027,.013,.04),'blush')
        ball((j*.135,-.137,1.606),(.087,.068,.078),'blush',n=28)
        stitches(lambda t:(j*(.135+.081*cos(pi*t)), -.14-.023*sin(pi*t),1.606-.072*sin(pi*t)),12)
        # Small dark eyes in almond-shaped sockets.
        ball((j*.077,-.178,1.694),(.056,.024,.041),'blush',n=24)
        ball((j*.077,-.187,1.694),(.042,.021,.027),'white',n=28)
        ball((j*.075,-.203,1.696),(.024,.009,.024),'iris',n=24)
        ball((j*.075,-.21,1.697),(.017,.005,.018),'ink')
        ball((j*.075-.006,-.215,1.704),(.0045,)*3,'white')
        def lid(t):
            return V((j*(.034+.088*t),-.204+.016*t*t,1.688+.031*sin(pi*t)-.003*t))
        cord(lambda t:lid(t)+V((0,0,.008)),.010,'skin')
        cord(lid,.004,'leather')
        cord(lambda t:(j*(.034+.087*t),-.2+.018*t*t,1.688-.015*sin(pi*t)),.008,'skin')
        for k in range(2):
            cord(lambda t:(j*(.119+.028*t),-.169+.027*t,1.686-.011*k-.009*t),.0024,'patch')
        for k in range(17):
            h=rng.uniform(-.013,.013)
            cord(lambda t:(j*(.024+.118*t),-.191+.066*t*t-.011*sin(pi*t)+.45*h,
                           1.758+.022*sin(pi*t)-.039*t+h+.003*sin(7*t+k)),.0045,'cream' if k%4 else 'wool')
        for k in range(32):
            h=rng.uniform(-.025,.025)
            y=rng.uniform(-.014,.012)
            cord(lambda t:(j*(.004+.188*t),-.249+.082*t*t+y*sin(pi*(.23+.77*t)),
                           1.617-.031*sin(pi*t)+.032*t**6+h*sin(pi*(.23+.77*t))+.002*sin(10*t+k)),
                 .005,'cream' if k%5 else 'wool')
        for a in (.48,.82):
            def seam(t):
                angle=.22+1.08*t
                return (j*.228*sin(angle)*sin(a),-.205*sin(angle)*cos(a),1.662+.224*cos(angle))
            cord(seam,.002,'patch')
            stitches(lambda t:V(seam(t))+V((.004*j,0,0)),11)
    ball((0,-.208,1.671),(.044,.044,.068),'blush',n=24)
    ball((0,-.252,1.647),(.068,.061,.052),'nose',n=32)
    stitches(lambda t:(0,-.205*sin(1.36*t),1.662+.224*cos(1.36*t)),15)
    # Wool ringlets. Use a different pitch and tilt for each tuft.
    for j in (-1,1):
        for i in range(44):
            a=rng.uniform(1.1,3.14)
            z=rng.uniform(1.642,1.776)
            r=rng.uniform(.19,.24)-.28*(z-1.7)
            p=V((j*r*sin(a),-r*cos(a),z))
            ball(p,(.053,.05,.052),'wool',n=10)
            tilt=rng.uniform(-1.5,1.5)
            axis=V((j*sin(a),-cos(a),tilt)).normalized()
            tangent=V((cos(a),j*sin(a),0))
            up=axis.cross(tangent)
            span=rng.uniform(8,14)
            phase=rng.uniform(0,6)
            for k in range(4):
                size=rng.uniform(.023,.046)
                def lock(t):
                    u=t*span+phase+.16*k
                    return p+axis*(.045+.023*sin(u*.67))+(size+.005*sin(3*u))*(cos(u)*up+sin(u)*tangent)
                cord(lock,.006 if k==0 else .0028,'cream' if k!=2 else 'wool',count=28)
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
        ball((.279*j,0,1.34),(.112,.114,.108),'shirt','chest')
        ball((.288*j,-.01,1.241),(.111,.114,.205),'shirt',arm,-.49*j,n=24)
        ball((.35*j,-.02,1.123),(.111,.118,.065),'cream',arm,-.47*j,n=24)
        ball((.381*j,-.135,1.132),(.028,.019,.028),'brass',arm)
        ball((.431*j,-.051,.991),(.074,.074,.164),'skin',fore,-.44*j,n=24)
        ball((.499*j,-.076,.827),(.066,.032,.067),'skin',hand,-.35*j,n=20)
        for digit in ('thumb','index','middle','ring','little'):
            for k in range(1,4):
                name=digit+'.0'+str(k)+s
                bone=B[name]
                link(bone.head_local,bone.tail_local,.019 if digit=='thumb' else .016,'skin',name,12)
    mesh=bpy.data.meshes.new('Waiter • patchwork')
    mesh.from_pydata(verts,[],faces)
    for c,rgb in palette.items():mesh.materials.append(waiter_material(c,rgb,c not in ('iris','ink','white','brass','blue')))
    mesh.polygons.foreach_set('material_index',slots)
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.update()
    ob=bpy.data.objects.new('CHAR_WAITER_01',mesh)
    ob['mica_waiter']=True
    ob['waiter_revision']=2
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
    if name not in ('mica','waiter','cat'):raise ValueError('Expected mica, waiter or cat')
    def matches(o):
        return (name=='waiter' and o.get('waiter_revision')==2) or (name=='cat' and o.get('mica_cat'))
    template=next((o for o in R.children if matches(o)),None)
    if name!='mica' and template is None:
        template=(make_waiter if name=='waiter' else make_cat)(R)
        source_scene.collection.objects.link(template)
    for scene,rig in [(source_scene,R)]+[(S,o) for o in S.objects if S!=source_scene and 'actor_id' in o]:
        if rig!=R and name!='mica' and not any(matches(o) for o in rig.children):
            copy=template.copy()
            copy.parent=rig
            copy.modifiers['MICA'].object=rig
            copy['mica_temp']=True
            scene.collection.objects.link(copy)
        for obj in rig.children:
            if obj.type!='MESH':continue
            if obj.get('mica_waiter') or obj.get('mica_cat'):
                obj.hide_render=obj.hide_viewport=not matches(obj)
            elif name!='mica':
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
        shift={'waiter':.138,'cat':.114}.get(character(),0) if s[-1] not in contacts else 0
        rig.pose.bones[name].location=rest[name].inverted()@V((shift*j,0,0))
