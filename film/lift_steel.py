"""Stranded ropes, swaged sleeves and serviceable guide-ring joints, in metres."""
from functools import lru_cache
import math

import bpy
import numpy as np

from geometry import RAD,TAU,orbit_xy,mesh_data
from materials import material


GUIDE_LEVELS = (39, 168)
WOUND_RANGE = (-132.0, 254.0)


def drive_angles(level):
    return [RAD(a) for a in ((92,188,259,322) if level==39 else (13.5,103.5,193.5,283.5))]


def enamel(name,colour,steel):
    mat,g=material(name)
    local=g.node('ShaderNodeTexCoord').outputs['Object']
    seed=g.node('ShaderNodeObjectInfo').outputs['Random']
    point=g.vector('ADD',local,g.vector('SCALE',(1.73,3.19,1.04),seed))
    oxide=g.tile('rusty_painted_metal-Diffuse.jpg',g.vector('SCALE',point,0.69))
    scan=g.tile('metal_plate_02-Rough.jpg',g.vector('SCALE',point,1.15),True)
    stipple=g.noise(point,38,3.2,0.62)
    dust=g.noise(point,0.91,3.7,0.56)
    finish=g.vector('SCALE',colour,g.math('ADD',0.76,g.math('MULTIPLY',dust,0.33)))
    convex=g.node('ShaderNodeNewGeometry').outputs['Pointiness']
    edge=g.ramp(convex,[(0.50,0),(0.63,1)])
    wear=g.ramp(g.math('ADD',g.math('MULTIPLY',edge,0.46),g.math('MULTIPLY',stipple,0.76)),
                [(0.54,0),(0.67,0.9)])
    bare=g.vector('ADD',(0.085,0.089,0.09),g.vector('SCALE',oxide,0.45))
    mix=g.node('ShaderNodeMixRGB');g.put(mix.inputs[0],wear)
    g.put(mix.inputs[1],finish);g.put(mix.inputs[2],bare)
    bs=g.node('ShaderNodeBsdfPrincipled');g.put(bs.inputs['Base Color'],mix.outputs[0])
    g.put(bs.inputs['Metallic'],g.math('ADD',steel,g.math('MULTIPLY',wear,0.78-steel)))
    g.put(bs.inputs['Roughness'],g.math('ADD',0.34,g.math('MULTIPLY',scan,0.24)))
    bs.inputs['Coat Weight'].default_value=0.13
    bs.inputs['Coat Roughness'].default_value=0.41
    bump=g.node('ShaderNodeBump');bump.inputs['Distance'].default_value=0.0012
    bump.inputs['Strength'].default_value=0.24;g.put(bump.inputs['Height'],stipple)
    g.put(bs.inputs['Normal'],bump.outputs[0]);g.finish(bs.outputs[0])
    return mat


@lru_cache(maxsize=1)
def service_grate():
    from industrial import Steelwork
    steel=Steelwork()
    for j in range(31):
        steel.box('grate',0,0,-1.14+j*0.076,0,3.40,0.013,0.076)
    for j in range(16):
        steel.box('grate',0,-1.65+j*0.22,0,0.024,0.013,2.36,0.020)
    for y in (-1.19,1.19):
        steel.box('grate',0,0,y,-0.027,3.56,0.072,0.15)
    for x in (-1.745,1.745):
        steel.box('grate',0,x,0,-0.027,0.07,2.43,0.15)
    return mesh_data('Galvanized service grate · open 76 mm bar pitch',*steel.parts['grate'])


def service_platform(stage,frame,angle,m):
    deck=stage.group('Cable service landing',orbit_xy(17.4,angle,0.98),frame,(0,0,angle))
    stage.obj('Open service grating',service_grate(),m['silver'],(0,0,0.15),deck)
    for side in (-1,1):
        stage.box('Landing stringer',(0,side*1.22,-0.09),(3.62,0.11,0.41),m['dark'],0.028,deck)
        for x in (-1.51,1.51):
            stage.box('Grate retaining clip',(x,side*1.10,0.202),(0.13,0.095,0.022),m['dark'],0.004,deck)
            stage.tube('M16 clip bolt',(x,side*1.10,0.221),0.019,0.022,m['silver'],deck,seg=6)
    # The cable drive faces the outer service deck. The faceplate and
    # cooling passages are above the floor, with access from the landing.
    stage.box('Drive access cover',(-0.69,0,1.35),(0.077,1.50,1.44),m['dark'],0.041,deck)
    for y in (-0.63,0.63):
        for h in (0.74,1.34,1.95):
            stage.tube('Access cover retainer',(-0.637,y,h),0.069,0.064,m['silver'],deck,(0,RAD(90),0),seg=6)
    for k in range(8):
        stage.box('Drive ventilation blade',(-0.632,0,0.93+0.107*k),(0.055,0.95,0.038),m['silver'],0.008,deck,(0,RAD(-21),0))


def radial_service_bridge(stage,frame,m):
    # The inner pivot is bolted to the 39 m crown. The two cantilevered girders
    # carry an outboard hoist house and the open catwalk between them.
    bridge=stage.group('Radial service bridge',(12.3,9.1,1.65),frame,(0,0,RAD(75.8)))
    for y in (-.96,.96):
        stage.box('Crane sill girder',(11.85,y,1.07),(23.9,.23,1.34),m['dark'],.056,bridge)
        for z in (.39,1.75):
            stage.box('Riveted crane flange',(11.85,y,z),(24.03,.46,.105),m['silver'],.022,bridge)
        stage.bar('Cantilever heel brace',(-.28,y,-2.50),(5.72,y,.48),.21,m['hull'],bridge)
        for x in (1.35,4.7,8.05,11.4,14.75,18.1,21.45):
            stage.box('Rivet splice plate',(x,y+math.copysign(.134,y),1.08),(.48,.055,1.24),m['silver'],.018,bridge)
            for z in (.65,1.49):
                stage.tube('Gantry splice pin',(x,y+math.copysign(.189,y),z),.082,.082,m['dark'],bridge,(RAD(90),0,0),seg=6)
        stage.tube('Cantilever heel bearing',(.23,y,-.08),.62,.45,m['hull'],bridge,(RAD(90),0,0),seg=36)
    for i in range(7):
        x=1.75+3.45*i
        stage.box('Gantry cross bearer',(x,0,1.5),(.16,2.32,.33),m['dark'],.027,bridge)
        plate=stage.obj('Open crane catwalk',service_grate(),m['silver'],(x,0,1.72),bridge)
        plate.scale=(.964,.82,1)
    stage.box('Suspended drive machinery house',(12.7,0,2.62),(8.85,2.16,1.69),m['dark'],.155,bridge)
    stage.box('Enamel machinery roof',(12.7,0,3.51),(8.96,2.24,.16),m['hull'],.058,bridge)
    for x in (9.23,11.42,13.61,15.8):
        stage.box('Gantry maintenance door',(x,-1.10,2.62),(1.70,.071,1.31),m['dark'],.040,bridge)
        stage.box('Door latch',(x+.57,-1.15,2.63),(.10,.09,.28),m['silver'],.013,bridge)
    for x in (8.3,16.9):
        stage.box('Amber equipment marker',(x,-1.16,3.24),(.46,.057,.14),m['yellow'],.012,bridge)
    for y in (-.71,.71):
        stage.bar('Hoist loading arm',(18.7,y,1.78),(24.02,y,3.08),.15,m['hull'],bridge)
        stage.bar('Hoist jib stay',(21.4,y,1.78),(24.02,y,3.08),.09,m['silver'],bridge)
    stage.bar('Hoist head axle',(24.02,-.88,3.08),(24.02,.88,3.08),.16,m['dark'],bridge)


@lru_cache(maxsize=4)
def wire_rope(radius):
    # Six outer bundles actually wind around the core. Each cross-section
    # is circular in the plane normal to its own helical centreline.
    bottom,top=WOUND_RANGE
    pitch=radius*13.8
    layers=math.ceil((top-bottom)/pitch*16)+1
    z=np.linspace(bottom,top,layers)
    theta=z*TAU/pitch
    ring=np.arange(8)*TAU/8
    parts=[];quads=[]
    indices=np.arange(layers*8,dtype=np.int32).reshape(layers,8)
    adjacent=np.roll(indices,-1,axis=1)
    faces=np.stack((indices[:-1],adjacent[:-1],adjacent[1:],indices[1:]),axis=-1).reshape(-1,4)
    for strand in range(6):
        a=theta+strand*TAU/6
        radial=np.column_stack((np.cos(a),np.sin(a),np.zeros_like(a)))
        tangent=np.column_stack((-0.645*radius*TAU/pitch*np.sin(a),
                                  0.645*radius*TAU/pitch*np.cos(a),np.ones_like(a)))
        tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
        side=np.cross(tangent,radial)
        centre=0.645*radius*radial;centre[:,2]=z
        vertices=centre[:,None,:]+0.355*radius*(radial[:,None,:]*np.cos(ring)[None,:,None]
                                                +side[:,None,:]*np.sin(ring)[None,:,None])
        parts.append(vertices.reshape(-1,3));quads.append(faces+strand*layers*8)
    verts=np.concatenate(parts).astype(np.float32);polys=np.concatenate(quads)
    mesh=bpy.data.meshes.new(f'Six spiral steel bundles · {radius*2:.2f} m')
    mesh.vertices.add(len(verts));mesh.vertices.foreach_set('co',verts.ravel())
    mesh.loops.add(polys.size);mesh.loops.foreach_set('vertex_index',polys.ravel())
    mesh.polygons.add(len(polys));mesh.polygons.foreach_set('loop_start',np.arange(0,polys.size,4,dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(polys),dtype=bool));mesh.update(calc_edges=True)
    return mesh


def drawn_steel():
    mat,g=material('Drawn wire · zinc, dark grease and burnished strands')
    pos=g.node('ShaderNodeTexCoord').outputs['Object']
    streak=g.noise(g.vector('MULTIPLY',pos,(77,77,2.6)),1,3,0.59)
    mottling=g.noise(pos,4.9,4,0.62)
    base=g.ramp(g.math('ADD',g.math('MULTIPLY',streak,0.68),g.math('MULTIPLY',mottling,0.32)),
                [(0.23,(0.049,0.058,0.064)),(0.48,(0.15,0.17,0.18)),(0.74,(0.45,0.47,0.46))])
    bs=g.node('ShaderNodeBsdfPrincipled');g.put(bs.inputs['Base Color'],base)
    bs.inputs['Metallic'].default_value=0.87
    g.put(bs.inputs['Roughness'],g.ramp(streak,[(0.25,0.24),(0.71,0.51)]))
    bump=g.node('ShaderNodeBump');bump.inputs['Distance'].default_value=0.0016
    bump.inputs['Strength'].default_value=0.33;g.put(bump.inputs['Height'],streak);g.put(bs.inputs['Normal'],bump.outputs[0])
    g.finish(bs.outputs[0]);return mat


def suspension(stage,shaft,m):
    wire=drawn_steel()
    for bundle in range(8):
        a=TAU*(bundle+0.30)/8
        for j in range(-2,3):
            radius=(0.19 if j%2==0 else 0.10) if bundle in (3,4,6) else (0.096 if j%2==0 else 0.054)
            x,y,_=orbit_xy(15.55+j*0.19,a+j*0.023)
            ob=stage.obj('Main tension rope · six wound strands',wire_rope(radius),wire,(x,y,0),shaft)
            ob.rotation_euler.z=(bundle*0.23+j*0.46)
            # Align the entire tension line through the two transition sockets.
            # Remote lengths sit below the angular resolution of the near lay.
            for bottom,top in ((-4690,WOUND_RANGE[0]),(WOUND_RANGE[1],9500)):
                stage.bar('Continuous tension line',(x,y,bottom),(x,y,top),radius,m['dark'],shaft,seg=12)
            for z in WOUND_RANGE:
                stage.tube('Swaged rope socket',(x,y,z),radius*1.12,0.91,m['silver'],shaft,seg=16)


def transfer_joints(stage,shaft,m):
    for z in GUIDE_LEVELS:
        for a in drive_angles(z):
            joint=stage.group('Cable transfer · bolted fork',orbit_xy(15.6,a,z),shaft,(0,0,a))
            for side in (-1,1):
                y=side*1.30
                stage.box('Fork cheek plate',(1.53,y,-0.52),(4.86,0.15,0.94),m['hull'],0.055,joint)
                stage.bar('Tension diagonal',(-0.68,y,-2.67),(3.72,y,-0.24),0.145,m['dark'],joint)
                stage.bar('Clevis hydraulic rod',(-0.55,y,-2.39),(1.52,y,-1.32),0.090,m['silver'],joint)
                stage.box('Walkway toe plate',(2.05,y,1.22),(4.73,0.09,0.19),m['primer'],0.02,joint)
                for j in range(5):
                    x=0.12+j*0.91
                    stage.bar('Guardrail stanchion',(x,y,1.21),(x,y,1.82),0.036,m['dark'],joint)
                    for h in (-0.75,-0.27):
                        stage.tube('Structural flange bolt',(x,y+side*0.10,h),0.084,0.08,m['silver'],joint,(RAD(90),0,0),seg=6)
                stage.bar('Intermediate guardrail',(0.12,y,1.52),(3.76,y,1.52),0.027,m['silver'],joint)
                for x in (-0.51,3.66):
                    stage.tube('Pressed clevis boss',(x,y+side*0.075,-0.62),0.29,0.16,m['dark'],joint,(RAD(90),0,0),seg=20)
                    stage.tube('Hexagonal pin retainer',(x,y+side*0.18,-0.62),0.16,0.065,m['silver'],joint,(RAD(90),0,0),seg=6)
            # The top of each drive cowl is directly below the shaft camera.
            stage.box('Drive cowl inspection cover',(0,0,3.59),(1.43,1.58,0.082),m['silver'],0.052,joint)
            for x in (-0.63,0.63):
                for y in (-0.68,0,0.68):
                    stage.tube('Captive top bolt',(x,y,3.65),0.073,0.056,m['dark'],joint,seg=6)
            for j in range(8):
                stage.box('Drive cowl vent',(-0.35+j*0.10,0.1,3.64),(0.042,0.71,0.025),m['carbon'],0.007,joint)
