"""A biped domestic cat with a plush silver mackerel tabby coat.
The strands share the skin's weights and render without a particle cache.
"""
import random


def cat_material(name,rgb):
    mat=bpy.data.materials.new('Tabby / '+name)
    mat.diffuse_color=(*rgb,1)
    mat.use_nodes=True
    tree=mat.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value=(*rgb,1)
    if name in ('iris','pupil','gold','glint'):
        shader.inputs['Roughness'].default_value=.18
        if name=='glint':
            shader.inputs['Emission Color'].default_value=(*rgb,1)
            shader.inputs['Emission Strength'].default_value=1.2
    elif name in ('rose','pad'):
        shader.inputs['Roughness'].default_value=.52
    else:
        shader.inputs['Roughness'].default_value=.83
        shader.inputs['Sheen Weight'].default_value=.18
        noise=tree.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=185
        noise.inputs['Detail'].default_value=3
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.44
        bump.inputs['Distance'].default_value=.002
        tree.links.new(noise.outputs[0],bump.inputs['Height'])
        tree.links.new(bump.outputs[0],shader.inputs['Normal'])
    return mat


def make_cat(rig):
    rng=random.Random(973)
    palette=dict(slate=(.19,.208,.231),silver=(.32,.345,.37),smoke=(.107,.122,.14),
        charcoal=(.018,.019,.025),black=(.006,.005,.008),cream=(.81,.79,.733),
        pearl=(.574,.575,.56),pupil=(.003,.006,.005),iris=(.227,.51,.22),
        gold=(.65,.48,.093),glint=(1,1,1),rose=(.52,.146,.122),pad=(.245,.08,.082),
        ear=(.53,.238,.218))
    colors={k:i for i,k in enumerate(palette)}
    verts,faces,slots,weights=[],[],[],{}
    def add(p,b):
        i=len(verts)
        verts.append(tuple(p))
        if isinstance(b,str):weights.setdefault((b,1),[]).append(i)
        else:
            for name,w in b.items():
                if w>.0001:weights.setdefault((name,round(w,3)),[]).append(i)
        return i
    def face(inds,c):
        faces.append(inds)
        slots.append(colors[c])
    def skin(p):
        s=smooth((p.z-.88)/.24)
        c=smooth((p.z-1.09)/.22)
        return {'pelvis':1-s,'spine':s-c,'chest':c}
    def grid(fn,mat,bone,n,m,fur=0):
        # The first parameter runs pole to pole, the second around a ring.
        start=len(verts)
        for i in range(n+1):
            for j in range(m):
                p=V(fn(i/n,j/m))
                add(p,bone(p) if callable(bone) else bone)
                if not i:continue
                a=start+i*m+j
                b=start+i*m+(j+1)%m
                center=V(fn((i-.5)/n,(j+.5)/m))
                c=mat(center,(i-.5)/n,(j+.5)/m) if callable(mat) else mat
                face((a-m,b-m,b,a),c)
        if not fur:return
        for i in range(n):
            for j in range(m):
                a=start+i*m+j
                b=start+i*m+(j+1)%m
                p=V(verts[a])
                u=V(verts[b])-p
                v=V(verts[a+m])-p
                normal=u.cross(v)
                amount=int(normal.length*15600+rng.random())
                if not amount:continue
                normal.normalize()
                for _ in range(amount):
                    t,h=rng.random(),rng.random()
                    root=p+u*t+v*h
                    c=mat(root,(i+h)/n,(j+t)/m) if callable(mat) else mat
                    group=bone(root) if callable(bone) else bone
                    w=rng.uniform(.00065,.00195)
                    length=fur*rng.uniform(.48,1.25)
                    sweep=V((rng.uniform(-.4,.4),rng.uniform(-.26,.38),-.74))
                    direction=(normal*.73+sweep-normal*sweep.dot(normal)).normalized()
                    width=direction.cross(V((rng.random()-.5,rng.random()-.5,rng.random()-.5))).normalized()*w
                    root-=normal*.002
                    tip=root+direction*length
                    middle=root.lerp(tip,.48)+normal*(length*.109)
                    k=add(root-width,group)
                    add(root+width,group)
                    add(middle+width*.55,group)
                    add(middle-width*.55,group)
                    add(tip,group)
                    if rng.random()<.23:
                        c={'slate':'silver','silver':'pearl','smoke':'slate','charcoal':'black','cream':'pearl'}.get(c,c)
                    face((k,k+1,k+2,k+3),c)
                    face((k+3,k+2,k+4),c)
    def oval(p,r,c,b='head',fur=0,tilt=0,n=24):
        center=V(p)
        q=Q((0,1,0),tilt)
        def point(t,u):
            a=(t-.5)*3.14158
            return center+q@V((r[0]*cos(a)*sin(2*pi*u),-r[1]*cos(a)*cos(2*pi*u),r[2]*sin(a)))
        grid(point,c,b,n//2,n,fur)
    def cord(fn,r,c,b='head',n=16,m=8,fur=0):
        centers=[V(fn(i/n)) for i in range(n+1)]
        frames=[]
        right=V((1,0,0))
        for i in range(n+1):
            d=(centers[min(n,i+1)]-centers[max(0,i-1)]).normalized()
            if abs(right.dot(d))>.999:right=d.orthogonal()
            right=(right-d*right.dot(d)).normalized()
            frames.append((right,d.cross(right)))
        def ring(t,u):
            i=round(n*t)
            x,y=frames[i]
            return centers[i]+(r(t) if callable(r) else r)*(x*cos(2*pi*u)+y*sin(2*pi*u))
        grid(ring,c,b,n,m,fur)
    def body(p,t,u):
        a=min(u,1-u)*2*pi
        if a<.39+.23*sin(4*pi*t)+.26*(1-t):return 'pearl' if t<.68 else 'cream'
        if a>1.08+.30*sin(t*37) and cos(44*t+2.6*cos(a)+.3*sin(5*a))>.61:return 'charcoal'
        return 'smoke' if a>2.4 else 'slate'
    def barrel(t,u):
        a=(t-.5)*3.14158
        w=cos(a)*(.356-.085*sin(a))
        return (w*sin(2*pi*u),-.043-w*.89*cos(2*pi*u),1.022+.51*sin(a))
    grid(barrel,body,skin,76,112,.044)
    oval((0,0,1.402),(.203,.19,.203),'silver','neck',.045,n=36)
    def mask(p,t,u):
        x,z=abs(p.x),p.z
        if p.y<-.045:
            if z<1.55+.037*cos(x*14):return 'pearl'
            if z>1.713:
                if abs(x-(.032+.046*sin((z-1.737)*11)))<.014 and z>1.735:return 'charcoal'
                if x<.019 and z>1.778:return 'charcoal'
                if abs(x-.135+.24*(z-1.76))<.019 and z>1.757:return 'charcoal'
            if x>.155 and abs(z-1.62-.26*(x-.155))<.013:return 'charcoal'
            if x>.185 and abs(z-1.571-.085*(x-.185))<.011:return 'charcoal'
            if x<.055 and z<1.758:return 'silver'
        if p.y>.02 and cos(49*z+9*p.y)>.52:return 'charcoal'
        return 'slate'
    oval((0,-.032,1.65),(.292,.243,.236),mask,fur=.031,n=128)
    oval((0,-.222,1.525),(.12,.081,.069),'cream',fur=.012,n=32)
    for j,s in sides:
        # Broad, gently concave ears with a dark outer rim and pink lining.
        def ear(t,u):
            w=(1-t)**.72
            return (j*(.164+.091*t)+.114*w*sin(2*pi*u),
                    -.05+.061*t-.079*w*cos(2*pi*u),1.765+.249*t)
        def lining(p,t,u):
            if t>.89:return 'charcoal'
            if .12<t<.817 and min(u,1-u)<.138:return 'ear'
            return 'smoke'
        grid(ear,lining,'head',32,48,.015)
        # Almond-shaped eye rims, green irises, warm inner ring and catchlights.
        for y,rx,rz,c in [(-.247,.077,.073,'charcoal'),(-.255,.068,.064,'iris'),
                          (-.266,.048,.051,'gold'),(-.271,.036,.055,'pupil')]:
            oval((j*.109,y,1.677),(rx,.023,rz),c,tilt=-j*.16,n=40)
        oval((j*.109-.014,-.294,1.703),(.012,.006,.013),'glint')
        oval((j*.109+.012,-.294,1.668),(.0045,.003,.005),'glint',n=12)
        cord(lambda t:(j*(.052+.112*t),-.241+.043*t,1.755+.014*sin(pi*t)-.014*t),
             lambda t:.012*sin(pi*t)+.002,'pearl')
        oval((j*.063,-.264,1.578),(.094,.073,.066),'cream',fur=.009,n=36)
        cord(lambda t:(j*.077*t,-.324-.006*sin(pi*t),1.567-.022*sin(pi*t)-.005*t),.0037,'black')
        for k in range(3):
            for h in range(2):
                oval((j*(.077+.019*h),-.337+.005*h,1.576+.012*k-.004*h),(.0028,)*3,'smoke',n=8)
            cord(lambda t:(j*(.091+.307*t),-.33+.026*t,1.575+.014*k+(.106*k-.071)*t-.064*t*t),
                 lambda t:.0021*(1-.9*t),'cream',n=22,m=5)
        def bands(p,t,u):
            return 'charcoal' if cos(17*t+.6*sin(2*pi*u))>.53 else 'slate'
        for name,p,r,angle in [('upper_arm',(.302,-.01,1.238),(.101,.103,.213),-.49),
                               ('forearm',(.428,-.05,.987),(.084,.085,.176),-.43),
                               ('thigh',(.128,0,.694),(.15,.161,.312),.03),
                               ('shin',(.154,0,.333),(.116,.125,.248),-.04)]:
            oval((j*p[0],p[1],p[2]),r,bands,name+s,.026,j*angle,36)
        oval((j*.256,0,1.333),(.109,.11,.112),'slate','chest',.026)
        oval((j*.16,-.068,.105),(.136,.171,.103),'silver','foot'+s,.017)
        for k in range(3):
            oval((j*(.16+.078*(k-1)),-.185+.013*abs(k-1),.069),(.057,.085,.062),'pearl','foot'+s,.012)
        hand='hand'+s
        oval((j*.504,-.074,.818),(.084,.059,.084),'silver',hand,.013,-.35*j)
        oval((j*.502,-.018,.814),(.044,.012,.033),'pad',hand,tilt=-.35*j)
        for digit in ('thumb','index','middle','ring','little'):
            name=digit+'.01'+s
            bone=B[name]
            p=bone.head_local.lerp(bone.tail_local,.27)
            oval(p,(.024,.042,.042),'pearl',name,.008,-.32*j,16)
            oval(p+V((0,.04,0)),(.014,.006,.016),'pad',name,n=12)
    cord(lambda t:(0,-.324,1.566+.037*t),.004,'black')
    oval((0,-.326,1.61),(.042,.021,.024),'black')
    oval((0,-.337,1.612),(.037,.017,.021),'rose')
    for j in (-1,1):oval((.022*j,-.352,1.608),(.006,.003,.004),'pad',n=12)
    # The tail inherits pelvis travel. A relative shape key adds a quiet sway.
    tail=len(verts)
    def plume(t):
        return (.548*sin(2.25*t),.205+.41*t,.806-.36*sin(4.14*t))
    cord(plume,lambda t:.079*(1-.19*t)*min(1,sqrt(max(0,(1-t)*14))),
         lambda p,t,u:'charcoal' if t>.9 or cos(37*t)>.33 else 'silver','pelvis',72,26,.04)
    mesh=bpy.data.meshes.new('Silver tabby')
    mesh.from_pydata(verts,[],faces)
    for c,rgb in palette.items():mesh.materials.append(cat_material(c,rgb))
    mesh.polygons.foreach_set('material_index',slots)
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.update()
    ob=bpy.data.objects.new('CHAR_TABBY_01',mesh)
    ob['mica_cat']=True
    ob.parent=rig
    for (name,w),indices in weights.items():
        group=ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
        group.add(indices,w,'REPLACE')
    mod=ob.modifiers.new('MICA','ARMATURE')
    mod.object=rig
    mod.use_deform_preserve_volume=True
    ob.shape_key_add(name='Basis')
    sway=ob.shape_key_add(name='Tail sway')
    for i in range(tail,len(verts)):
        x,y,z=verts[i]
        strength=smooth((y-.23)/.36)
        sway.data[i].co=(x+.184*strength,y-.025*strength,z+.117*strength)
    sway.driver_add('value').driver.expression='0.5+0.5*sin(frame*0.124)'
    return ob
