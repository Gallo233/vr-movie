import math
import random

import bpy
from mathutils import Vector

from geometry import RAD, TAU, animate, key_light, area_light
from materials import Graph, space_world, pbr
from orbital_earth import ocean


def build_rings(scene,s,m):
    from ring_particles import populate as resolve_particles
    from ring_volume import populate as build_ring_layer
    from saturn import gas_surface,upper_atmosphere,sunlight_direction
    scene.world=space_world('Outer solar system')
    scale=4800
    angles=(RAD(24),RAD(-14),RAD(2))
    parent=s.group('Saturn and its rings',Vector((20,103,15))*scale,rot=angles)
    parent.scale=(scale,)*3
    position=parent.matrix_basis@Vector((8,-99.90,0))
    anchor=s.group('A-ring encounter · physical metres',position,rot=angles)
    gas=s.ball('Saturn', (0,0,0),(44.7,44.7,40.33),gas_surface(),parent,seg=256,rings=128)
    animate(gas,'rotation_euler',[(90,(0,0,0)),(126,(0,0,RAD(6)))],linear=True)
    upper_atmosphere(s,gas)
    build_ring_layer(s,parent,anchor)
    resolve_particles(s,anchor)
    earth=ocean(s,Vector((-71,162,-14))*scale,10.3*scale,(0,RAD(-13),RAD(71)))
    animate(earth,'rotation_euler',[(90,(0,RAD(-13),RAD(71))),(126,(0,RAD(-13),RAD(76)))],linear=True)
    moon_mat=pbr('Dusty ice · moonlet',(0.34,0.33,0.30),0.09,0.80)
    s.ball('Shepherd moon',Vector((-24,111,9))*scale,Vector((2.1,2.02,1.96))*scale,moon_mat,seg=64,rings=32)
    s.ball('Far moon',Vector((81,154,29))*scale,Vector((3.7,3.7,3.68))*scale,moon_mat)
    key_light(s,'Glancing sunlight',sunlight_direction(parent),4.0,(1,0.97,0.91),0.35)


def ring_camera(scene,stage,wide):
    anchor=bpy.data.objects['A-ring encounter · physical metres']
    planet=bpy.data.objects['Saturn and its rings']
    # The surveyed outer rim fills 82% of a 22 mm rectilinear view. The VR
    # lens remains a full hemisphere. Keep the Cassini solar-phase direction.
    radial=(Vector((-.45,-6.12,1.06))-planet.location).normalized()
    establish=stage.obj('Audience · Saturn and the complete outer rim',wide.data.copy(),
                        pos=planet.location+radial*(875157.154/4800*planet.scale.x))
    establish.rotation_euler=Vector((.20723194,.97820735,.01285868)).to_track_quat('-Z','Y').to_euler()
    near=stage.obj('Audience · close A-ring encounter',wide.data.copy(),parent=anchor)
    near.rotation_euler=Vector((-0.13,1.0,-0.145)).to_track_quat('-Z','Y').to_euler()
    animate(near,'location',[(108,(-1.9,-1.1,5.60)),(126,(1.6,2.2,5.51))])
    scene.timeline_markers.new('Saturn · entire ring system',frame=90*90+1).camera=establish
    scene.timeline_markers.new('Saturn · cloud bands and crossing rings',frame=99*90+1).camera=wide
    scene.timeline_markers.new('Resolved ice · A ring',frame=108*90+1).camera=near
    scene['wide_camera']=wide.name
    scene['close_camera']=near.name


def build_horizon(scene):
    world=bpy.data.worlds.new('Black hole · ray-transfer sky')
    world.use_nodes=True
    g=Graph(world.node_tree)
    sky=g.env('lensed-stars.exr',raw=True)
    scan=g.env('disk-intersections.exr',raw=True)
    channels=g.node('ShaderNodeSeparateXYZ'); g.put(channels.inputs[0],scan)
    rr,az,power=channels.outputs[0],channels.outputs[1],channels.outputs[2]
    time=g.node('ShaderNodeValue','Accretion time in seconds').outputs[0]
    animate(time,'default_value',[(126,0.0),(162,36.0)],linear=True)
    speed=g.math('DIVIDE',0.032,g.math('MAXIMUM',0.11,g.math('POWER',rr,1.5)))
    flow=g.math('SUBTRACT',g.math('MULTIPLY',az,TAU),g.math('MULTIPLY',time,speed))
    coord=g.node('ShaderNodeCombineXYZ')
    g.put(coord.inputs[0],g.math('COSINE',flow))
    g.put(coord.inputs[1],g.math('SINE',flow))
    g.put(coord.inputs[2],g.math('MULTIPLY',rr,8.5))
    texture=g.noise(coord.outputs[0],4,4.5,0.65,0.47)
    turbulence=g.noise(coord.outputs[0],2.7,5,0.7,2.35)
    streaks=g.math('SINE',g.math('ADD',g.math('MULTIPLY',rr,204),g.math('MULTIPLY',turbulence,22.0)))
    emissivity=g.math('MULTIPLY',g.ramp(texture,[(0.21,0.18),(0.39,0.45),(0.57,0.88),(0.77,1.0)]),
                      g.math('ADD',0.91,g.math('MULTIPLY',streaks,0.09)))
    gain=g.math('MULTIPLY',power,emissivity)
    color=g.ramp(rr,[(0.24,(1,0.79,0.56)),(0.37,(1,0.59,0.30)),(0.58,(0.92,0.34,0.14)),
                     (0.78,(0.64,0.16,0.075)),(1,(0.37,0.08,0.045))],'Disk temperature')
    disk=g.vector('SCALE',color,gain)
    bg=g.node('ShaderNodeBackground','Escaping rays and disk emission')
    g.put(bg.inputs['Color'],g.vector('ADD',sky,disk))
    g.finish(bg.outputs[0],world=True)
    scene.world=world


def build_monolith(scene,s,m):
    scene.world=space_world('Aphelion · closing sky')
    slab=s.box('Monolith · 1 to 4 to 9',(1.4,21,2.5),(1.06,4.24,9.54),m['stone'],0.028)
    animate(slab,'location',[(162,(2.0,26,-0.7)),(181,(1.65,24.7,2.7)),(198,(1.3,24.4,3.3))])
    animate(slab,'rotation_euler',[(162,(RAD(2),RAD(-4),RAD(38))),(198,(RAD(2),RAD(-4),RAD(53)))])
    ocean(s,(-37,214,-33),43,(RAD(-23),0,RAD(117)))
    # Distant icy fragments supply occlusion as the dark slab rises.
    rng=random.Random(135)
    dust=pbr('Distant ice',(0.26,0.29,0.32),0.38,0.42,texture=False)
    for i in range(30):
        a=rng.uniform(0,TAU)
        rr=rng.uniform(14,32)
        pos=(math.cos(a)*rr,rng.uniform(65,126),math.sin(a)*rr*0.45)
        scale=rng.uniform(0.07,0.35)
        s.ball('Ice fragment',pos,(scale*1.4,scale,scale*0.73),dust,seg=8,rings=4)
    key_light(s,'Starlight rim',(0.59,-0.76,-0.29),4.3,(0.77,0.83,1),0.8)
    area_light(s,'Long softbox · distant ring reflection',(-8,29,9),(1.5,24,3),6400,(0.49,0.61,1),5.0)


def station_environment(scene,s):
    from mathutils import Matrix

    scene.world=space_world('Home orbit')
    # Camera-visible sky exposure for the sunlit EVA. The fill stays independent.
    stars=next(n for n in scene.world.node_tree.nodes if n.label=='NASA celestial atlas')
    stars.inputs['Strength'].default_value=0.00032
    # The STS-112 limb fit preserves a 420.7 km physical observer altitude.
    orientation=Matrix(((0.320457669507, -0.871855572412, 0.370371088111),
                       (0.879514067182, 0.419060353405, 0.225484868302),
                       (-0.351798077998, 0.253488226666, 0.901100344722)))
    earth=ocean(s,(-169990.860985, 1131166.75624, -1482914.01609),1756800,orientation.to_euler())
    weather=next(o for o in earth.children if o.name.startswith('Orbital atmosphere'))
    droplets=next(n for n in weather.active_material.node_tree.nodes
                  if n.label=='Water droplets in the finite cloud column')
    extinction=droplets.inputs['Density'].links[0].from_node
    # 0.035 g/m³ of water at a 10 µm effective radius. Convert physical metres
    # to the distance units used for this globe in the station set.
    extinction.inputs[0].default_value=0.00525*earth['earth_radius_m']/earth.scale.x
    surface=next(n for n in earth.active_material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shoreline=surface.inputs['Roughness'].links[0].from_node
    shoreline.color_ramp.elements[0].color=(0.12,0.12,0.12,1)
    scene.cycles.max_bounces=18
    scene.cycles.volume_bounces=14
    key_light(s,'Raking solar key',(0.664006531239, 0.473126024008, -0.579005181789),4.6,(1,0.97,0.91),0.53)
    area_light(s,'Earth bounce',(-24,15,-17),(-2,49,5),10200,(0.38,0.59,1),31)
