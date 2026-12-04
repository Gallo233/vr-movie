"""A twin centrifuge assembled from shared, full-detail habitat and truss modules."""
import math

import bpy
from mathutils import Matrix, Vector
from geometry import Set, TAU, RAD, animate, orbit_xy, mesh_data
from materials import ASSETS
from eva_cloth import fit_working_suit


def instance(stage, name, collection, pos, rotation, parent):
    obj=stage.group(name,pos,parent,rotation)
    obj.instance_type='COLLECTION'
    obj.instance_collection=collection
    return obj


def habitat(m,index):
    collection=bpy.data.collections.new('Habitat tooling '+str(index+1))
    s=Set(collection)
    # Local X follows the ring, Y points outboard, Z faces the docking approach.
    s.box('Pressure vessel',(0,0,0),(3.45,2.18,2.36),m['hull'],0.34)
    s.box('Expansion bellows',(-1.69,0,0),(0.24,1.88,1.97),m['carbon'],0.16)
    for x in (-1.33,1.33):
        s.box('Titanium frame',(x,0.01,0),(0.115,2.22,2.35),m['silver'],0.045)
    s.box('Glazing cassette',(0,0.15,1.17),(2.44,0.77,0.17),m['dark'],0.10)
    for i in range(5):
        s.box('Recessed window',(-0.96+i*0.48,0.15,1.267),(0.375,0.46,0.031),
              m['warm'] if (index+i)%4 else m['glass'],0.06)
    s.box('Thermal blanket',(0,-0.63,1.115),(2.60,0.47,0.23),m['foil'],0.10)
    for x in (-0.9,-0.15,0.62):
        s.box('Blanket binding',(x,-0.63,1.235),(0.038,0.44,0.025),m['silver'],0.008)
    for i in range(5):
        s.box('Heat rejection fin',(-0.91+i*0.37,1.075,-0.25),(0.19,0.15,0.94),
              m['dark'],0.03)
    s.box('Service door',(0.86,0.88,0.94),(0.55,0.44,0.48),m['silver'],0.06)
    if index%2==0:
        s.box('Identification band',(-1.15,-0.35,1.18),(0.22,0.95,0.10),m['orange'])
    s.bar('EVA handrail',(-1.18,0.84,1.32),(1.12,0.84,1.32),0.038,m['yellow'])
    for x in (-1.08,0.98):
        s.bar('Handrail foot',(x,0.84,1.16),(x,0.84,1.32),0.034,m['dark'])
    s.label(f'R{index+1}  /  HAB',(0,-0.94,1.12),0.18,m['carbon'])
    return collection


def truss(stage,m,start,end,root):
    xys=[(-1.09,-1.09),(1.09,-1.09),(1.09,1.09),(-1.09,1.09)]
    for x,y in xys:
        stage.bar('Truss chord',(x,y,start),(x,y,end),0.14,m['silver'],root)
    n=8
    for i in range(n):
        z=start+(end-start)*i/n
        zn=start+(end-start)*(i+1)/n
        for f,(x,y) in enumerate(xys):
            nx,ny=xys[(f+1)%4]
            stage.bar('Lattice diagonal',(x,y,z),(nx,ny,zn),0.079,m['silver'],root)
            stage.bar('Lattice tie',(x,y,z),(nx,ny,z),0.083,m['dark'],root)


def solar_wing(s,m,root,side):
    wing=s.group('Solar array '+('A' if side<0 else 'B'),(side*3.1,0,-16),root)
    s.bar('Array boom',(0,0,0),(side*31.5,0,0),0.27,m['silver'],wing)
    for j in range(4):
        x=side*(6+j*7)
        for sign in (-1,1):
            y=sign*2.45
            s.box('Hinged photovoltaic frame',(x,y,0),(6.72,4.30,0.22),m['hull'],0.045,wing)
            s.box('Blue cell field',(x,y,0.14),(6.43,4.10,0.08),m['solar'],0.025,wing)
            for k in range(1,11):
                s.box('Cell string busbar',(x-3.14+k*0.565,y,0.187),(0.032,4.03,0.018),m['silver'],0.004,wing)
            for k in (-1,0,1):
                s.box('Transverse busbar',(x,y+k*1.08,0.189),(6.37,0.037,0.018),m['dark'],0.004,wing)
    return wing


def build_shuttle(s,m,root):
    craft=s.group('Courier 07 · flight envelope',parent=root)
    s.ball('Command pressure hull',(0,0,0),(2.55,1.07,1.12),m['hull'],craft)
    s.box('Service keel',(-0.32,0,-0.47),(3.72,1.94,0.71),m['dark'],0.23,craft)
    s.ball('Faceted bridge',(1.0,0,0.45),(1.25,0.88,0.67),m['glass'],craft,seg=32,rings=16)
    for sign in (-1,1):
        s.box('Outrigger',(0.02,sign*1.4,-0.20),(2.6,1.12,0.24),m['hull'],0.09,craft,
              (0,RAD(4),sign*RAD(-13)))
        nac=s.group('Outboard engine',(-1.05,sign*1.79,-0.25),craft,(0,-math.pi/2,0))
        s.turning('Nacelle cowling',(0,0,0),[(0.18,-1.0),(0.37,-0.71),(0.43,0.29),(0.31,0.82)],m['silver'],nac,seg=32)
        s.ring('Exhaust lip',(0,0,0.82),0.30,0.036,m['dark'],nac,seg=36)
        s.tube('Ion exhaust',(0,0,0.83),0.245,0.024,m['cold'],nac,seg=36)
        s.box('Signal stripe',(-0.2,sign*1.42,-0.043),(1.7,0.11,0.035),m['orange'],0.012,craft)
    s.label('07',(-0.68,0,1.035),0.47,m['carbon'],craft)
    s.ball('Dorsal transponder',(-1.26,0,0.9),(0.13,0.13,0.09),m['red'],craft,seg=16,rings=8)
    animate(craft,'location',[(0,(-36,-7,27)),(19,(-24,-1.5,25)),(36,(-8,3,24)),
                              (48,(1.5,4.3,24.5)),(65,(20,6,27)),(72,(29,6.7,29))])
    animate(craft,'rotation_euler',[(0,(0,RAD(-3),RAD(15))),(36,(0,RAD(1),RAD(13))),
                                    (72,(0,RAD(-2),RAD(7)))])
    craft['envelope_radius_m']=3.35
    return craft


def insulation_sleeve(s,root,material,a,b,seed):
    axis=b-a
    verts=[]
    faces=[]
    rings,sides=75,48
    for j in range(rings):
        t=j/(rings-1)
        for k in range(sides):
            u=TAU*k/sides
            phase=TAU*t*8.5+1.28*math.sin(3*u+seed)+0.50*math.sin(u-7*t)
            crease=(0.5+0.5*math.cos(phase))**6
            wrinkle=0.008*math.sin(11*u+35*t+seed)+0.006*math.cos(23*u-9*t)
            radius=0.215+0.035*crease+wrinkle
            verts.append((radius*math.cos(u),radius*math.sin(u),t*axis.length))
            if j:
                a0=(j-1)*sides+k
                a1=(j-1)*sides+(k+1)%sides
                faces.append((a0,a1,a1+sides,a0+sides))
    mesh=mesh_data('Stitched insulation · actual fold relief',verts,faces,True)
    sleeve=s.obj('Quilted Beta-cloth sleeve',mesh,material,a,root)
    sleeve.rotation_euler=axis.to_track_quat('Z','Y').to_euler()


def optical_grille(s,imager,m):
    # The front louvre has open cells so the black optical element can be
    # seen between thin walls from either eye.
    vertices=[]
    faces=[]
    radius=.019
    for row in range(-10,11):
        for column in range(-10,11):
            x=math.sqrt(3)*radius*(column+(row%2)*.5)
            y=1.5*radius*row
            if math.hypot(x,y)+radius>.266:
                continue
            first=len(vertices)
            for z,r in ((.509,radius),(.538,radius),(.538,radius-.0018),(.509,radius-.0018)):
                for side in range(6):
                    a=TAU*(side+.5)/6
                    vertices.append((x+r*math.cos(a),y+r*math.sin(a),z))
            for band in range(3):
                for side in range(6):
                    a=first+6*band+side
                    b=first+6*band+(side+1)%6
                    faces.append((a,b,b+6,a+6))
    s.obj('Optical hood honeycomb',mesh_data('Open optical hood cells',vertices,faces),m['carbon'],parent=imager)


def eva_station(s,m,root):
    mount=s.group('Outer maintenance berth',parent=root)
    mount.matrix_basis=root.matrix_basis.inverted()@Matrix.Translation((26.5,59.4,11.05))
    root=mount
    # The NASA asset is a single high-resolution EMU. Keep all its UVs,
    # material assignments and embedded backpack/shoulder artwork.
    bpy.ops.import_scene.gltf(filepath=str(ASSETS/'emu.glb'))
    suit=next(o for o in bpy.context.selected_objects if o.type=='MESH')
    for col in list(suit.users_collection):
        col.objects.unlink(suit)
    s.collection.objects.link(suit)
    suit.data.transform(suit.matrix_world.copy())
    suit.matrix_world=Matrix.Identity(4)
    mins=[min(v.co[i] for v in suit.data.vertices) for i in range(3)]
    maxs=[max(v.co[i] for v in suit.data.vertices) for i in range(3)]
    suit.data.transform(Matrix.Translation((-(mins[0]+maxs[0])*0.5,-(mins[1]+maxs[1])*0.5,-mins[2])))
    fit_working_suit(suit,ASSETS.parent/'measurements/suit-flight-parts.npz')
    for mat in suit.data.materials:
        if not mat or not mat.node_tree:
            continue
        tree=mat.node_tree
        bs=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if not bs:
            continue
        # The archived conversion sets KHR_materials_transmission=1 and
        # IOR=1 even on opaque white fabric and the life-support backpack.
        bs.inputs['Transmission Weight'].default_value=0
        bs.inputs['IOR'].default_value=1.46
        bs.inputs['Specular IOR Level'].default_value=0.34
        visor=mat.name.endswith(('blinn1SG','blinn3SG'))
        if visor:
            bs.inputs['Base Color'].default_value=(0.53,0.34,0.14,1)
            bs.inputs['Metallic'].default_value=0.96
            bs.inputs['Roughness'].default_value=0.115
            bs.inputs['Coat Weight'].default_value=0.29
            continue
        bs.inputs['Roughness'].default_value=0.68
        if mat.name.endswith('lambert2SG'):
            tex=tree.nodes.new('ShaderNodeTexCoord')
            weave=tree.nodes.new('ShaderNodeTexNoise')
            weave.inputs['Scale'].default_value=790
            weave.inputs['Detail'].default_value=2
            tree.links.new(tex.outputs['Object'],weave.inputs['Vector'])
            bump=tree.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=0.00045
            bump.inputs['Strength'].default_value=0.34
            tree.links.new(weave.outputs['Fac'],bump.inputs['Height'])
            tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
            bs.inputs['Sheen Weight'].default_value=0.23
    suit.name='EMU exterior inspection · NASA'
    suit.parent=root
    suit.rotation_mode='XYZ'
    # Project the working attitude against the flight lens. The helmet
    # leads the boot to the right of frame, as in NASA's STS-112 exposure.
    eye=Vector((27.395,55.60,13.04))
    forward=(Vector((26.64,60.59,12.40))-eye).normalized()
    right=forward.cross(Vector((0,0,1))).normalized()
    up=right.cross(forward).normalized()
    spine=(right*math.sin(RAD(42))+up*math.cos(RAD(42))+forward*.10).normalized()
    toward=-forward+right*.67-up*.12
    front=(toward-spine*toward.dot(spine)).normalized()
    working=Matrix((front.cross(spine),front,spine)).transposed()
    suit.rotation_euler=working.to_euler()
    restraint=Vector((0,0,.12))
    # The registered left sole bottoms at z=0. Position its centre on the
    # actual platform surface. The heel and toe fittings turn with the sole.
    sole=Vector((-.08584,.32388,0))
    suit.location=restraint-working@sole
    grip_local=max((Vector((-.2433,.5229,1.1673)),Vector((.4461,.3361,1.1671))),
                   key=lambda p:(working@p).dot(right))
    grip=suit.location+working@grip_local
    suit['registered_sole_local_m']=list(sole)
    suit['registered_glove_local_m']=list(grip_local)
    joint=[Vector((-8,-5,0.75)),Vector((-5.5,-1.2,-0.62)),
           Vector((-2.5,-0.1,-1.0)),restraint]
    s.box('Arm base fixture',joint[0],(1.44,1.20,0.48),m['dark'],0.08,root)
    for i,(a,b) in enumerate(zip(joint,joint[1:])):
        axis=b-a
        s.bar('Manipulator graphite backbone',a,b,0.19,m['dark'],root,seg=36)
        insulation_sleeve(s,root,m['fabric'],a+axis*0.045,b-axis*0.052,i*1.8)
        for k in range(5):
            u=(k+0.08)/5
            s.bar('Insulation binding',a+axis*(u+0.025),a+axis*(u+0.037),0.248,m['solar'],root,seg=56)
        s.ball('Manipulator elbow housing',b,(0.36,0.32,0.31),m['hull'],root,seg=48,rings=24)
        s.tube('Elbow actuator',b+Vector((0,-0.19,0)),0.26,0.28,m['dark'],root,(RAD(90),0,0))
        s.tube('Actuator cover',b+Vector((0,-0.35,0)),0.21,0.045,m['silver'],root,(RAD(90),0,0))
        for k in range(8):
            angle=TAU*k/8
            p=b+Vector((0.17*math.cos(angle),-0.385,0.17*math.sin(angle)))
            s.tube('Captive elbow fastener',p,0.023,0.017,m['dark'],root,(RAD(90),0,0),seg=6)
    plate=s.group('Articulated EVA foot restraint',restraint,root,working.to_euler())
    s.box('Boot plate',(0,0,-.032),(.36,.50,.064),m['dark'],.014,plate)
    for x in (-.145,.145):
        s.bar('Toe keeper leg',(x,.14,-.008),(x,.158,.095),.012,m['silver'],plate)
        s.box('Heel cup wall',(x,-.16,.028),(.021,.13,.083),m['silver'],.007,plate)
    s.bar('Toe keeper crossbar',(-.145,.158,.095),(.145,.158,.095),.012,m['silver'],plate)
    cable=suit.location+working@Vector((.25,.18,.96))
    anchors=[cable,cable+Vector((.12,-.015,-.44)),restraint+Vector((.32,-.07,-.56)),
             restraint+Vector((-.44,.04,-.54)),joint[-2]+Vector((1.48,.16,.35))]
    curve=bpy.data.curves.new('Retractable safety line','CURVE')
    curve.dimensions='3D'
    curve.resolution_u=16
    curve.bevel_depth=0.009
    curve.bevel_resolution=3
    spline=curve.splines.new('BEZIER')
    spline.bezier_points.add(len(anchors)-1)
    for point,position in zip(spline.bezier_points,anchors):
        point.co=position
        point.handle_left_type=point.handle_right_type='AUTO'
    s.obj('EVA safety tether',curve,m['fabric'],parent=root)
    s.ball('Safety reel',anchors[-2],(.089,.060,.089),m['carbon'],root,seg=32,rings=16)
    housing=grip+right*.64-forward*.24-up*.035
    imager=s.group('Exterior inspection camera',housing,root,(RAD(72),RAD(21),RAD(-26)))
    s.turning('Insulated optical barrel',(0,0,0),[(0.25,-0.56),(0.36,-0.41),(0.36,0.35),(0.31,0.48)],
              m['fabric'],imager,seg=72)
    s.tube('Hood interior',(0,0,0.486),0.26,0.018,m['carbon'],imager,seg=72)
    s.tube('Optical element',(0,0,0.505),0.123,0.018,m['glass'],imager,seg=72)
    optical_grille(s,imager,m)
    for i in range(8):
        a=TAU*i/8
        s.bar('Barrel closure',orbit_xy(0.36,a,-0.24),orbit_xy(0.36,a,0.20),0.027,m['silver'],imager)
    handle_axis=(up*.86+right*.27-forward*.1).normalized()
    s.bar('Gloved equipment grip',grip-handle_axis*.083,grip+handle_axis*.083,.018,m['carbon'],root,seg=24)
    for sign in (-1,1):
        end=grip+handle_axis*(sign*.083)
        barrel=housing-right*.30+handle_axis*(sign*.17)
        s.bar('Grip stanchion',end,barrel,.022,m['dark'],root,seg=24)
        s.ball('Grip lug',barrel,(.05,.042,.05),m['silver'],root,seg=24,rings=12)


def build_station(collection,m):
    s=Set(collection)
    root=s.group('Asterion Station · assembly',(-2.4,52.0,5.8),rot=(RAD(67),RAD(-8),RAD(-22)))
    modules=[habitat(m,i) for i in range(4)]
    for k,(radius,z,count,spin) in enumerate([(25.7,5.8,44,0.024),(21.0,-6.7,36,-0.032)]):
        wheel=s.group('Primary centrifuge' if not k else 'Secondary centrifuge',(0,0,z),root)
        for dz in (-0.68,0.68):
            s.ring('Pressurized transit ring',(0,0,dz),radius,0.64,m['silver'],wheel,seg=240)
        s.ring('Outer service spine',(0,0,0),radius+1.25,0.18,m['dark'],wheel,seg=230)
        s.ring('Amber service rail',(0,0,0.75),radius+1.17,0.06,m['yellow'],wheel,seg=230,sides=8)
        for i in range(count):
            a=math.tau*i/count
            instance(s,f'Habitat {i+1:02}',modules[i%4],orbit_xy(radius,a),(0,0,a-math.pi/2),wheel)
        for i in range(8):
            a=TAU*i/8
            for delta in (-0.030,0.030):
                s.bar('Radial lift stringer',orbit_xy(3.9,a+delta,-0.64),orbit_xy(radius-1,a+delta,0),0.25,m['hull'],wheel)
            s.bar('Pressurized lift',orbit_xy(3.3,a,-0.03),orbit_xy(radius-0.85,a,0),0.36,m['silver'],wheel)
            for j in range(5):
                r=5.7+(radius-8.3)*j/5
                s.bar('Lift service rung',orbit_xy(r,a-0.032,0.42),orbit_xy(r,a+0.032,0.42),0.073,m['dark'],wheel)
                rn=r+(radius-8.3)/5
                s.bar('Triangulated lift web',orbit_xy(r,a-0.034,-0.5),
                      orbit_xy(rn,a+0.034,0.6),0.092,m['silver'],wheel)
                s.bar('Lift utility main',orbit_xy(r,a+0.038,0.72),
                      orbit_xy(rn,a+0.038,0.72),0.078,m['foil'],wheel)
        s.turning('Rotary bearing',(0,0,0),[(3.7,-1.1),(4.4,-0.7),(4.4,0.5),(3.60,1.0)],m['silver'],wheel)
        animate(wheel,'rotation_euler',[(0,(0,0,k*0.216)),(72,(0,0,k*0.216+72*spin))],linear=True)
    s.turning('Modular pressure hull',(0,0,0),[(1.36,-14),(1.72,-13),(1.72,-10),(2.85,-8.4),
        (2.82,-3.5),(2.35,-2.9),(2.48,-1),(3.10,0),(3.10,2),(2.53,3.45),(2.62,9.9),
        (2.12,11.3),(2.12,13.3),(1.84,14.4)],m['hull'],root,seg=112)
    for z in (-11.8,-8.1,-2.8,1.6,8.7,12.5):
        r=1.83 if z < -10 else (2.25 if z>11 else 2.88)
        s.ring('Module flange',(0,0,z),r,0.12,m['silver'],root)
    for i in range(12):
        a=TAU*i/12
        pos=orbit_xy(2.70,a,5)
        s.box('Folded thermal jacket',pos,(0.24,1.10,3.95),m['foil'],0.095,root,(0,0,a))
        s.bar('Utility conduit',orbit_xy(2.85,a,-7),orbit_xy(2.85,a,8.6),0.089,m['silver'],root)
    truss(s,m,-27,-13.1,root)
    for side in (-1,1):
        solar_wing(s,m,root,side)
        for i in range(3):
            x=side*(3.95+1.53*i)
            s.ball('Insulated cryogenic tank',(x,0,-4.3),(0.87,0.94,2.61),m['foil'],root,seg=42,rings=24)
            for z in (-5.5,-3.1):
                s.ring('Tank retention strap',(x,0,z),0.82,0.07,m['silver'],root,seg=48,sides=8)
            s.bar('Feed manifold',(x,0,-6.8),(side*2.8,0,-8.2),0.11,m['silver'],root)
        for i in range(3):
            s.box('Folded thermal radiator',(side*(3.8+i*1.21),-3.2,2.4),(1.03,0.20,5.9),
                  m['hull'],0.07,root,(RAD(6),side*RAD(8),0))
            for j in range(7):
                s.box('Radiator channel',(side*(3.8+i*1.21),-3.36,0.21+j*0.66),
                      (0.92,0.07,0.045),m['silver'],0.012,root)
    s.turning('Docking vestibule',(0,0,14),[(1.97,0),(2.22,0.3),(2.22,1.12),(1.65,1.6)],m['dark'],root)
    s.ring('Capture ring',(0,0,15.65),1.63,0.12,m['hull'],root)
    s.tube('Recessed docking hatch',(0,0,15.59),1.48,0.06,m['glass'],root)
    s.ring('Lock lighting',(0,0,15.68),1.40,0.040,m['warm'],root,sides=8)
    for i in range(12):
        a=TAU*i/12
        s.box('Capture guide',orbit_xy(1.91,a,15.29),(0.34,0.23,0.68),m['orange'] if i%3==0 else m['silver'],0.06,root,(0,0,a))
    # A real seven-window cupola makes the scale legible from the second shot.
    cup=s.group('Seven-window observation cupola',(-4.0,-1.2,9.4),root,(RAD(-22),RAD(-24),0))
    s.turning('Cupola pressure housing',(0,0,0),[(1.85,-0.8),(2.04,-0.36),(1.69,0.87),(1.08,1.25)],m['hull'],cup,seg=6)
    s.tube('Zenith window',(0,0,1.28),0.84,0.065,m['glass'],cup,seg=48)
    for i in range(6):
        a=TAU*i/6
        s.box('Observation window',orbit_xy(1.72,a,0.26),(0.12,1.33,0.82),m['glass'],0.12,cup,(0,RAD(-16),a))
    eva_station(s,m,root)
    shuttle=build_shuttle(s,m,root)
    return root,shuttle
