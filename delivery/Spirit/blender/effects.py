"""Variant B. Procedural effects on the shared absolute timeline."""
import bpy, bmesh, random
from math import sin, cos, pi
from mathutils import Vector as V


def apply(effects,s,sp,cfg,event,key,flame,initial,light,smooth):
    if 'appear' in effects:
        destination=sp.location.copy()
        size=sp.scale.copy()
        for t in range(cfg["frames"]):
            fade=event('appear',t)
            pos=destination+V((.8*(1-fade),0,.048*sin((t-cfg['events']['appear'][0])*.082)-.25*(1-fade)))
            key(sp,t+1,location=pos,scale=size*max(.00001,fade))
    if 'mist' in effects:
        rng=random.Random(24)
        # A cloud of moving wisps, deliberately simple for blocking.
        fx=bpy.data.collections.new('08 • Apparition')
        s.collection.children.link(fx)
        for i in range(28):
            data=bpy.data.meshes.new('Wisp')
            bm=bmesh.new()
            bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
            bm.to_mesh(data)
            bm.free()
            data.materials.append(bpy.data.materials['Mist'])
            o=bpy.data.objects.new('Wisp',data)
            fx.objects.link(o)
            phase=rng.uniform(0,2*pi)
            start=cfg['events']['mist'][0]+i
            for j in range(17):
                k=j/16
                radius=.49*sin(k*pi)
                theta=phase+4*k
                key(o,start+1+4*j,location=(3.73-1.15*k+radius*cos(theta),11+radius*sin(theta),.47+2.08*k),
                    scale=V((.074,.184,.046))*max(.0001,sin(k*pi)))
    if 'extinguish' in effects or 'black' in effects:
        for t in range(cfg["frames"]):
            strength=event('ignite',t)*(1-event('extinguish',t) if 'extinguish' in effects else 1)*(1+.09*sin(2*t)+.05*sin(t*.56))
            key(flame,t+1,scale=initial*max(.00001,strength))
            key(light,t+1,energy=98*strength)
            key(s.objects['Pool 2'].data,t+1,energy=(40+460*smooth((t-cfg['cut_to_cast_frame']+1)/25))*(1-event('extinguish',t) if 'extinguish' in effects else 1))
            key(s.view_settings,t+1,exposure=-15*event('black',t) if 'black' in effects else 0)
