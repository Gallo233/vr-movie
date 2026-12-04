"""A cloud-level elevator crossing with a fully modelled ground engine in the same view."""
import math

import bpy
from mathutils import Vector

from geometry import RAD, TAU, animate, orbit_xy, key_light, area_light
from materials import Graph, material


SUN_ELEVATION=RAD(26.0)
SUN_AZIMUTH=RAD(-42.0)
SUN_ENERGY=5.1
SUN_COLOUR=(1.0,0.90,0.78)


def sky():
    world=bpy.data.worlds.new('Alpine daylight · physical atmosphere')
    world.use_nodes=True
    g=Graph(world.node_tree)
    daylight=g.node('ShaderNodeTexSky','Multiple-scattering atmosphere')
    daylight.sky_type='MULTIPLE_SCATTERING'
    daylight.sun_disc=False  # A scene sun supplies the shadowing and forward scatter.
    daylight.sun_elevation=SUN_ELEVATION
    daylight.sun_rotation=SUN_AZIMUTH
    daylight.altitude=3700
    daylight.air_density=0.88
    daylight.aerosol_density=1.12
    light=g.node('ShaderNodeBackground')
    g.put(light.inputs['Color'],daylight.outputs[0])
    light.inputs['Strength'].default_value=0.115
    g.finish(light.outputs[0],world=True)
    return world


def plume_volume():
    mat,g=material('Plasma · advected filaments and recombination halo')
    co=g.node('ShaderNodeTexCoord').outputs['Generated']
    xyz=g.node('ShaderNodeSeparateXYZ')
    g.put(xyz.inputs[0],co)
    z=xyz.outputs['Z']
    xy=g.vector('MULTIPLY',g.vector('SUBTRACT',co,(0.5,0.5,0)),(1,1,0))
    radius=g.vector('LENGTH',xy)
    time=g.node('ShaderNodeValue','Jet convection').outputs[0]
    animate(time,'default_value',[(72,0.0),(90,-2.7)],linear=True)
    wind=g.node('ShaderNodeCombineXYZ')
    g.put(wind.inputs[2],time)
    advect=g.vector('ADD',g.vector('MULTIPLY',co,(4.0,4.0,12.0)),wind.outputs[0])
    eddy=g.noise(advect,1.7,4.5,0.62,0.72)
    cells=g.math('SINE',g.math('ADD',g.math('MULTIPLY',z,73.0),g.math('MULTIPLY',eddy,5.6)))
    width=g.math('ADD',g.math('ADD',0.12,g.math('MULTIPLY',z,0.135)),
                 g.math('ADD',g.math('MULTIPLY',eddy,0.16),g.math('MULTIPLY',cells,0.021)))
    ratio=g.math('DIVIDE',radius,width)
    radiance=g.ramp(ratio,[(0,1.0),(0.19,0.94),(0.42,0.42),(0.65,0.14),(0.83,0.047),(0.995,0)])
    tint=g.ramp(ratio,[(0,(0.87,0.96,1)),(0.22,(0.47,0.82,1)),(0.48,(0.075,0.42,1)),
                        (0.75,(0.042,0.16,0.85)),(1,(0.08,0.09,0.60))])
    fluctuations=g.ramp(eddy,[(0.19,0.12),(0.46,0.50),(0.64,1.10),(0.83,1.8)])
    vol=g.node('ShaderNodeVolumePrincipled')
    vol.inputs['Density'].default_value=0.0
    g.put(vol.inputs['Emission Color'],tint)
    g.put(vol.inputs['Emission Strength'],g.math('MULTIPLY',0.027,g.math('MULTIPLY',radiance,fluctuations)))
    g.finish(vol.outputs[0],volume=True)
    return mat




def engine(s,m):
    from terrain import SITE
    from industrial import reactor_plant
    root=s.group('Planetary Engine · ground installation',SITE)
    root.scale=(52.8,52.8,49.2)
    terrain_line=-0.6
    for j,(r,z,h) in enumerate([(42,1.7,3.4),(34,5.50,4.2),(25,10.8,5.3)]):
        s.turning('Octagonal machinery apron',(0,0,z),[(r,-h/2),(r,h/2-0.45),(r-0.7,h/2)],
                  m['dark'] if j%2==0 else m['hull'],root,seg=8)
        for k in range(8):
            a=TAU*(k+0.5)/8
            bay=s.group('Recessed plant bay',orbit_xy(r*0.925,a,z),root,(0,0,a))
            s.box('Open service gallery',(0,0,0),(0.7,r*0.54,h*0.74),m['carbon'],0.08,bay)
            for side in (-1,1):
                s.box('Recess edge girder',(0.46,side*r*0.272,0),(0.9,0.49,h*0.94),m['silver'],0.06,bay)
            s.box('Overhanging thermal cornice',(0.44,0,h*0.48),(2.1,r*0.70,0.44),m['hull'],0.08,bay)
            for n in range(7):
                yp=(n-3)*r*0.079
                s.bar('Gallery diagonal',(0.52,yp-0.8,-h*0.34),(0.52,yp+0.8,h*0.34),0.15,m['silver'],bay)
                if (j+k+n)%3==0:
                    s.box('Machinery bay task light',(0.57,yp,h*0.32),(0.14,0.96,0.12),m['warm'],0.02,bay)
    # Conveyor causeways and transformer yards give the lower tiers a human scale.
    for a in (RAD(226),RAD(255),RAD(298),RAD(14)):
        bay=s.group('Fuel handling right of way',rot=(0,0,a),parent=root)
        s.box('Conveyor trestle',(62,0,2.0),(44,3.0,1.0),m['primer'],0.13,bay)
        for k in range(10):
            x=42+4.3*k
            for side in (-1,1):
                s.bar('Trestle vertical',(x,side*1.2,terrain_line),(x,side*1.2,3.7),0.16,m['dark'],bay)
                s.bar('Trestle bracing',(x,side*1.2,1),(x+4.3,side*1.2,3.4),0.11,m['silver'],bay)
                s.bar('Conveyor gallery rail',(x,side*1.2,3.7),(x+4.3,side*1.2,3.7),0.052,m['yellow'],bay)
            if k in (2,5,8):
                s.box('Transformer housing',(x,5.2,1.45),(3.9,2.75,3),m['hull'],0.13,bay)
    for a in (RAD(214),RAD(278),RAD(327)):
        crane=s.group('Portal crane',orbit_xy(37,a,8.3),root,(0,0,a))
        crane.scale=(0.48,0.48,0.48)
        for y in (-2.8,2.8):
            s.bar('Portal frame',(0,y,0),(1.5,y,8.6),0.30,m['primer'],crane)
            s.bar('Portal frame',(3.2,y,0),(1.5,y,8.6),0.30,m['primer'],crane)
        for x in (0.92,2.08):
            for z in (8.4,9.4):
                s.bar('Crane bridge chord',(x,-6.2,z),(x,6.2,z),0.11,m['yellow'],crane)
            for j in range(10):
                y=-6.2+j*1.24
                s.bar('Crane jib diagonal',(x,y,8.4),(x,y+1.24,9.4),0.07,m['yellow'],crane)
        s.box('Hoist trolley',(1.50,-1.2,8.27),(1.33,1.14,0.58),m['dark'],0.12,crane)
    s.turning('Terraced foundation',(0,0,0),[(34,0),(33,3),(29,4.3),(29,7),(24,8.5),
        (23,12),(17,14.5),(16,18),(13,20)],m['dark'],root,seg=64)
    s.turning('Lower containment drum',(0,0,0),[(28,8.8),(31,10.3),(31,13.0),(29.6,13.9),
        (28.6,16.1),(25,17.3),(24.4,21.2),(23.1,23.6),(19.0,25.8)],m['frost'],root,seg=160)
    for r,z in ((30.7,11.7),(28.9,14.5),(24.7,18.9),(23.6,22.6)):
        s.ring('Forged pressure seam',(0,0,z),r,0.17,m['silver'],root,seg=168)
    for k in range(21):
        az=TAU*(k+0.17)/21
        housing=s.group('Pressure relief manifold',orbit_xy(23.7,az,19.3),root,(0,0,az))
        for off in (-1.1,1.1):
            s.box('Vertical reinforced cheek',(0.72,off,1.83),(2.31,0.40,6.72),m['frost'],0.16,housing,(0,RAD(-13),0))
            s.bar('Fill header coupling',(0.89,off,1.12),(1.52,off,3.84),0.18,m['primer'],housing)
        s.box('Service hatch cassette',(0.89,0,2.33),(1.32,1.94,4.14),m['dark'],0.20,housing,(0,RAD(-13),0))
        for j in range(5):
            s.box('Pressure grille stiffener',(1.65-0.10*j,0,1.31+0.50*j),(0.11,1.60,0.09),m['silver'],0.02,housing)
    s.turning('Reactor pressure tower',(0,0,0),[(15,14),(16,19),(11.3,23),(10.6,32),
        (7.2,36),(7.3,42),(6.0,44.5)],m['silver'],root,seg=64)
    for k in range(8):
        a=TAU*k/8
        foot=orbit_xy(29,a,4.0)
        tip=orbit_xy(9.0,a,39)
        s.bar('Reactor support column',foot,tip,0.68,m['dark'],root,seg=12)
        s.bar('Coolant return',orbit_xy(25,a+0.09,8),orbit_xy(12.4,a+0.09,27),0.62,m['foil'],root)
        s.box('Heat exchange house',orbit_xy(24,a,8.5),(8.4,3.2,4.0),m['hull'],0.32,root,(0,0,a))
        s.box('Power station block',orbit_xy(36.2,a,2.25),(7.5,3.0,3.5),m['silver'],0.25,root,(0,0,a))
        s.bar('Foundation light',orbit_xy(28,a-0.052,7.5),orbit_xy(28,a+0.052,7.5),0.20,m['warm'],root)
    for z,r in [(10,24),(18,15.8),(24,12.4),(33,10.6),(39,7.5),(44,6.2)]:
        s.ring('Containment collar',(0,0,z),r,0.48,m['silver'],root,seg=112)
    for i in range(24):
        a=TAU*i/24
        s.box('Intake radiator',orbit_xy(29.8,a,4.7),(6.8,2.5,5.3),m['carbon'],0.30,root,(0,RAD(-12),a))
        for h in (2.4,3.5,4.6,5.7):
            s.box('Intake grille',orbit_xy(32.8,a,h),(0.32,2.28,0.19),m['silver'],0.035,root,(0,0,a))
        s.bar('Reactor feed line',orbit_xy(38,a,1.7),orbit_xy(22,a,11),0.48,m['orange'] if i%4==0 else m['dark'],root)
    s.ring('Ignition annulus',(0,0,44.4),5.7,0.70,m['cold'],root)
    for k in range(16):
        a=TAU*k/16
        s.box('Actuated nozzle petal',orbit_xy(6.6,a,44.7),(1.95,1.54,4.4),
              m['dark'] if k%3 else m['silver'],0.10,root,(0,RAD(-13),a))
    reactor_plant(s,root,m)
    s.box('Turbulent plasma volume',(0,0,179.3),(40,40,270),plume_volume(),0,root)
    nozzle=Vector(SITE)+Vector((0,0,44.7*root.scale.z))
    area_light(s,'Ignition light',nozzle+Vector((0,0,61)),nozzle-Vector((0,0,270)),26500000,(0.20,0.56,1),240)
    return root


def elevator(stage,m):
    from industrial import lift_hardware
    from guide_panels import mount_deck_covers
    from lift_steel import (GUIDE_LEVELS,drive_angles,enamel,radial_service_bridge,
                            service_grate,service_platform,suspension,transfer_joints)
    m={**m,'hull':enamel('Lift service enamel · worn edges',(0.75,0.77,0.73),0.09),
       'dark':enamel('Drive housings · graphite enamel',(0.049,0.061,0.071),0.37)}
    shaft=stage.group('Equatorial lift · guide assembly',(-12,35,0))
    radius=15.0
    for z in GUIDE_LEVELS:
        frame=stage.group('Guide frame '+str(z),(0,0,z),shaft)
        for dz,r,tube,mat in [(-0.77,radius,0.46,'dark'),(0.48,radius,0.42,'hull'),(0.69,14.13,0.17,'silver')]:
            stage.ring('Segmented guide rim',(0,0,dz),r,tube,m[mat],frame,seg=128)
        mount_deck_covers(stage,frame,m['dark'],m['silver'])
        for i in range(16):
            a=TAU*i/16
            stage.box('Replaceable ring panel',orbit_xy(radius,a,0.12),(0.84,4.67,0.81),
                      m['hull'] if i%4 else m['silver'],0.085,frame,(0,0,a))
            stage.bar('Diagonal web',orbit_xy(radius-0.19,a,-0.76),orbit_xy(radius-0.19,a+0.26,0.46),0.10,m['silver'],frame)
            stage.box('Ring joint cleat',orbit_xy(radius+0.16,a,0.20),(1.03,0.36,1.34),m['dark'],0.06,frame,(0,0,a))
            if i%2==0:
                stage.box('Guide light',orbit_xy(radius-0.53,a,0.24),(0.13,0.73,0.2),m['warm'],0.02,frame,(0,0,a))
        for i,a in enumerate(drive_angles(z)):
            p=orbit_xy(16,a,0)
            stage.box('Cable transfer deck',p,(6.2,2.8,1.17),m['dark'],0.17,frame,(0,0,a))
            service_platform(stage,frame,a,m)
            stage.bar('Transfer gusset',orbit_xy(14.8,a,-3),orbit_xy(18.5,a,0.05),0.28,m['silver'],frame)
            stage.box('Suspended machine room',orbit_xy(17.5,a,-0.72),(4.50,2.24,2.12),m['hull'],0.16,frame,(0,0,a))
            for j in range(5):
                stage.box('Radiator louvre',orbit_xy(16.18+j*0.55,a,-1.68),(0.11,2.28,0.52),m['dark'],0.025,frame,(0,0,a))
            for off in (-0.053,0.053):
                stage.bar('Underslung brace',orbit_xy(14.55,a+off,-3.4),orbit_xy(20.3,a+off,-0.29),0.21,m['silver'],frame)
                stage.bar('Deck safety railing',orbit_xy(15.1,a+off,1.8),orbit_xy(20.2,a+off,1.8),0.055,m['yellow'],frame)
            stage.box('Cable drive housing',orbit_xy(15.8,a,2.02),(1.74,2.12,2.79),m['dark'],0.21,frame,(0,0,a))
            stage.box('Upper drive cowl',orbit_xy(15.6,a,3.24),(2.13,2.40,0.64),m['hull'],0.11,frame,(0,0,a))
            if i==3:
                stage.label('LIFT   /   01',orbit_xy(16.8,a,1.17),0.53,m['carbon'],frame,(0,0,a+math.pi/2))
        if z==39:
            radial_service_bridge(stage,frame,m)
        stage.bar('Rail attachment cantilever',(14.1,-5.7,-0.2),(3.55,-5.94,-0.2),0.17,m['silver'],frame)
        stage.bar('Rail attachment diagonal',(14.1,-5.7,-2.4),(4.7,-5.94,-0.2),0.13,m['dark'],frame)
        lift_hardware(stage,frame,m)
    suspension(stage,shaft,m)
    transfer_joints(stage,shaft,m)
    for z in [-365,*range(-819,-4690,-450),*range(520,9500,450)]:
        r=23.3
        deck=stage.group('Load transfer crown '+str(z),(0,0,z),shaft)
        stage.ring('Distant load transfer ring',(0,0,0),r,0.73,m['hull'],deck,seg=128,sides=12)
        stage.ring('Lower torsion chord',(0,0,-2.6),r,0.47,m['silver'],deck,seg=128)
        for i in range(16):
            a=TAU*(i+0.60)/16
            b=a+TAU/16
            stage.bar('Ring shear truss',orbit_xy(r,a,-2.6),orbit_xy(r,b,0),0.21,m['dark'],deck)
            stage.bar('Crown vertical web',orbit_xy(r,a,-2.6),orbit_xy(r,a,0),0.24,m['silver'],deck)
            if i%2==0:
                for side in (-1,1):
                    da=side*0.034
                    stage.bar('Cable saddle girder',orbit_xy(15.52,a+da,-0.2),orbit_xy(r+1.6,a+da,-0.2),0.36,m['hull'],deck)
                    stage.bar('Cable saddle brace',orbit_xy(15.52,a+da,-0.2),orbit_xy(r,a+da,-2.45),0.20,m['silver'],deck)
                stage.box('Crown cable grip',orbit_xy(15.55,a,0),(1.8,4.3,1.8),m['dark'],0.18,deck,(0,0,a))
                stage.box('Distant drive station',orbit_xy(r+0.8,a,0.5),(3.3,4.2,2.4),m['hull'],0.17,deck,(0,0,a))
    # Load-bearing pylons flank the nearer guide ring. Their boxed flanges
    # carry the sheaves and cylinders, leaving the central travel lane open.
    for angle in (175,275,39):
        a=RAD(angle)
        pylon=stage.group('Traction pylon',orbit_xy(16.7,a,0),shaft,(0,0,a))
        if angle==275:
            # The eastern support is a continuous twin rail with one take-up
            # mechanism at each crown. Keep the intervening drop open.
            for side in (-1,1):
                stage.box('Guide carrier web',(0,side*.52,103.5),(.42,.12,131.4),m['dark'],.025,pylon)
                for x in (-.22,.22):
                    stage.box('Rail carrier flange',(x,side*.52,103.5),(.078,.24,131.4),m['silver'],.014,pylon)
                stage.bar('Continuous sheave line',(.35,side*.81,38),(.35,side*.81,169),.115,m['carbon'],pylon)
            for z in (40,81.5,126,167):
                stage.box('Bolted rail tie',(0,0,z),(.59,1.45,.34),m['hull'],.034,pylon)
            for z in (40,167):
                stage.box('Take-up base',(1.02,0,z),(2.65,2.24,.62),m['hull'],.08,pylon)
                for side in (-1,1):
                    stage.box('Take-up bearing cheek',(1.26,side*.83,z+.66),(1.49,.22,1.11),m['dark'],.085,pylon)
                stage.tube('Rope take-up sheave',(1.28,0,z+.93),.69,1.48,m['silver'],pylon,(RAD(90),0,0))
            continue
        stage.box('Continuous pylon web',(0.30,0,104),(0.77,1.57,133),m['dark'],0.085,pylon)
        for z in (43,65,87,109,131,153,164):
            stage.box('Compression spine',(0.3,0,z),(0.84,1.74,13.7),m['dark'],0.10,pylon)
            for side in (-1,1):
                stage.box('Gusset flange',(0.15,side*0.91,z),(1.40,0.25,13.7),m['hull'],0.06,pylon)
                for j in range(3):
                    h=z-7.7+j*7.7
                    stage.bar('External clevis strut',(0.9,side*1.17,h-3),(2.2,side*1.17,h+3),
                              0.19,m['silver'],pylon)
                    stage.tube('Clevis pin',(1.0,side*1.33,h-2.7),0.42,0.35,m['dark'],pylon,(RAD(90),0,0),seg=12)
            stage.bar('Lacquered hydraulic line',(1.20,-0.54,z-12),(1.20,-0.54,z+12),0.115,m['primer'],pylon)
            stage.bar('Braided power umbilical',(1.21,0.46,z-12),(1.21,0.46,z+12),0.14,m['carbon'],pylon)
            stage.box('Splice cap',(0.30,0,z-11.15),(2.24,2.94,1.2),m['silver'],0.09,pylon)
        for z in (40,67,83):
            stage.box('Winch bed',(1.5,0,z),(4.2,3.6,1.06),m['primer'],0.12,pylon)
            stage.tube('Cable traction drum',(2.3,0,z+1.1),0.91,2.65,m['dark'],pylon,(RAD(90),0,0))
            for yy in (-1.36,-0.52,0.52,1.36):
                stage.tube('Sheave cheek plate',(2.3,yy,z+1.1),1.09,0.14,m['silver'],pylon,(RAD(90),0,0))
        stage.label('T  /  04',(1.34,0,63.4),0.62,m['white'],pylon,(RAD(90),0,RAD(90)))
    dock=stage.group('Near maintenance saddle',(0,0,160.8),shaft)
    for start in (197,269):
        for i in range(4):
            a=RAD(start+6*i);b=a+RAD(6)
            for z,r in [(-.81,16.55),(.51,16.55),(-.81,17.78),(.51,17.78)]:
                stage.bar('Maintenance landing chord',orbit_xy(r,a,z),orbit_xy(r,b,z),.10,m['dark'],dock)
            stage.bar('Landing cross-brace',orbit_xy(17.78,a,-.81),orbit_xy(17.78,b,.51),.076,m['silver'],dock)
            stage.bar('Landing cross-member',orbit_xy(16.48,a,.46),orbit_xy(17.85,a,.46),.09,m['dark'],dock)
            grate=stage.obj('Open maintenance landing',service_grate(),m['silver'],
                            orbit_xy(17.16,(a+b)/2,.61),dock,(0,0,(a+b)/2))
            grate.scale=(1.22/3.56,1.79/2.43,1)
            stage.bar('Rail stanchion',orbit_xy(17.78,a,.51),orbit_xy(17.78,a,1.54),.038,m['dark'],dock)
            stage.bar('Walkway handrail',orbit_xy(17.78,a,1.54),orbit_xy(17.78,b,1.54),.034,m['silver'],dock)
        for a in (RAD(start),RAD(start+24)):
            stage.bar('Landing hanger',orbit_xy(15.12,a,6.72),orbit_xy(17.78,a,.46),.11,m['silver'],dock)
    for a in (RAD(203),RAD(282)):
        stage.box('Traction winding house',orbit_xy(17.2,a,1.89),(3.7,3.07,2.4),m['hull'],0.21,dock,(0,0,a))
        stage.box('Hoist access hatch',orbit_xy(19.07,a,1.97),(0.11,2.18,1.44),m['dark'],0.04,dock,(0,0,a))
        for j in range(6):
            stage.box('Hoist access grille',orbit_xy(19.139,a,1.48+j*0.18),(0.12,1.9,0.07),
                      m['silver'],0.014,dock,(0,0,a))
        stage.bar('Service hoist hanger',orbit_xy(15.03,a,7.2),orbit_xy(18.8,a,0.42),0.22,m['silver'],dock)
    # A carriage travels on its own lane, inside the clear bore of every guide ring.
    car=stage.group('Lift carriage 01',parent=shaft)
    for x in (3.55,5.65):
        stage.bar('Carriage guide rail',(x,-5.94,-4690),(x,-5.94,9500),0.11,m['silver'],shaft)
    stage.box('Carriage pressure cabin',(0,-0.35,0),(3.36,4.04,5.05),m['hull'],0.45,car)
    stage.box('Removable roof armature',(0,-0.41,2.51),(3.55,4.14,0.18),m['hull'],0.09,car)
    stage.box('Dorsal ID field',(0,-0.40,2.63),(2.48,3.1,0.08),m['carbon'],0.04,car)
    for x in (-1.29,1.29):
        stage.box('Number panel trim',(x,-.40,2.623),(.072,3.22,.073),m['hull'],.025,car)
    for y in (-2.0,1.2):
        stage.box('Number panel trim',(0,y,2.623),(2.63,.072,.073),m['hull'],.025,car)
    stage.label('01',(0,-0.39,2.68),1.12,m['white'],car)
    for x in (-1.44,1.44):
        stage.bar('Rooftop cable cleat',(x,-1.89,2.63),(x,1.31,2.63),0.068,m['silver'],car)
    for j in range(7):
        stage.box('Cooling intake slat',(-0.96+j*0.32,1.40,2.63),(0.115,0.33,0.12),
                  m['dark'],0.02,car)
    stage.box('Shock frame',(0,-2.34,0.21),(3.01,0.27,4.35),m['dark'],0.18,car)
    stage.box('Cab visor',(0,-2.50,1.02),(2.58,0.13,1.04),m['glass'],0.1,car)
    stage.label('01',(0,-2.51,-0.40),1.06,m['white'],car,(RAD(90),0,0))
    for x in (-1.63,1.63):
        stage.bar('Suspension post',(x,-1.80,-2.6),(x,-1.80,2.62),0.13,m['silver'],car)
        stage.box('Corner marker',(x,-1.98,1.58),(0.18,0.32,0.62),m['orange'],0.03,car)
    for x in (-1.05,1.05):
        for z in (-1.72,1.72):
            for side in (-1,1):
                stage.box('Bogie axle arm',(x+side*.19,1.85,z),(.09,.63,.17),m['hull'],.022,car)
            stage.tube('Bogie axle',(x,2.10,z),.076,.48,m['silver'],car,(0,RAD(90),0),seg=20)
            stage.tube('Guide bogie',(x,2.10,z),0.25,0.28,m['dark'],car,(0,RAD(90),0),seg=32)
    for z in (-2.0,-1.53,1.93):
        stage.box('Anti-impact bumper',(0,-0.40,z),(3.49,4.14,0.13),m['silver'],0.06,car)
    stage.box('Floor lighting',(0,-2.51,-1.78),(2.05,0.07,0.085),m['cold'],0.019,car)
    for side in (-1,1):
        stage.box('Crash pod cheek',(side*1.61,-0.50,0),(0.38,3.34,4.36),m['hull'],0.13,car)
        for y in (-1.93,1.13):
            stage.box('Corner arm clevis',(side*1.66,y,1.58),(0.39,0.51,1.10),m['dark'],0.07,car)
            stage.bar('Corner arm strut',(side*1.68,y,1.25),(side*2.09,y,2.43),0.13,m['silver'],car)
            stage.bar('Roof corner outrigger',(side*1.57,y,2.44),(side*2.16,y,2.44),0.19,m['hull'],car)
            stage.tube('Outrigger hinge pin',(side*2.06,y,2.42),0.22,0.47,m['primer'],car,(RAD(90),0,0),seg=24)
            stage.box('Outrigger rub strip',(side*2.17,y,2.46),(0.23,0.68,0.28),m['carbon'],0.06,car)
        for k in range(8):
            stage.box('Cab heat rejection grille',(side*1.83,-0.50,-1.00+k*0.22),
                      (0.11,2.37,0.095),m['carbon'],0.02,car)
        for z in (-2.28,2.35):
            stage.box('Bumper wear block',(side*1.47,-2.34,z),(0.54,0.52,0.39),m['primer'],0.065,car)
            stage.tube('Retaining screw',(side*1.46,-2.62,z),0.115,0.06,m['silver'],car,(RAD(90),0,0),seg=6)
    for k in range(7):
        stage.box('Traction intake grille',(-1.02+k*0.34,-2.52,-1.32),(0.17,0.11,0.42),m['dark'],0.02,car)
    animate(car,'location',[(72,(4.6,-8.4,45)),(90,(4.6,-8.4,89))],linear=True)
    car['horizontal_envelope_radius_m']=3.20
    shaft['clear_bore_radius_m']=13.96
    return shaft,car


def build_elevator(scene,s,m):
    from cloudscape import populate
    from terrain import ROOT,build as build_landscape
    from terrain_detail import add_foreground_survey
    from regional_detail import add_regional_survey
    scene.world=sky()
    ground=build_landscape(s)
    add_foreground_survey(ground,ROOT/'measurements/foreground-lidar.npz')
    far=next(ob for ob in s.collection.objects if ob.name.startswith('Distant Alpine horizon'))
    add_regional_survey(far,ROOT/'measurements/regional-alpine-survey.npz')
    engine(s,m)
    elevator(s,m)
    populate(s)
    scene.cycles.max_bounces=12
    scene.cycles.volume_bounces=12
    incoming=(-math.cos(SUN_ELEVATION)*math.cos(SUN_AZIMUTH),
              -math.cos(SUN_ELEVATION)*math.sin(SUN_AZIMUTH),-math.sin(SUN_ELEVATION))
    key_light(s,'Low sun across steelwork',incoming,SUN_ENERGY,SUN_COLOUR,0.53)


def engine_camera(scene,s,shaft_camera,cuts):
    from terrain import SITE
    shaft_cut,overlook_cut,cut,detail_cut=cuts
    panorama=s.obj('Audience · alpine weather front',shaft_camera.data.copy(),pos=(22,-26,99))
    panorama.rotation_euler=(RAD(74),0,RAD(-5))
    animate(panorama,'location',[(72,(22,-26,99)),(shaft_cut,(22.17,-25.82,99.08))])
    ground=s.obj('Audience · recovery works and reactor',shaft_camera.data.copy())
    first=Vector(SITE)+Vector((-1980,-3060,540))
    target=Vector(SITE)+Vector((-80,-150,1330))
    ground.rotation_euler=(target-first).to_track_quat('-Z','Y').to_euler()
    animate(ground,'location',[(cut,first),(90,first+Vector((1.8,1.1,0.15)))])
    scene.timeline_markers.new('Alpine horizon and the lift',frame=72*90+1).camera=panorama
    scene.timeline_markers.new('Lift shaft and surface works',frame=shaft_cut*90+1).camera=shaft_camera
    overlook=s.obj('Audience · over the lift crowns',shaft_camera.data.copy(),pos=(-29.9507,3.23964,231.3254))
    # Fit the poster perspective with the eye position. The headset retains
    # a level horizon; its user can roll and turn their head independently.
    overlook.rotation_euler=Vector((0.144919,0.164775,-0.975627)).to_track_quat('-Z','Y').to_euler()
    scene.timeline_markers.new('Lift bore and lower crown',frame=overlook_cut*90+1).camera=overlook
    scene.timeline_markers.new('Recovery intakes and engine',frame=cut*90+1).camera=ground
    detail=s.obj('Audience · at the recovery manifolds',shaft_camera.data.copy())
    az=RAD(249);axis=Vector((math.cos(az),math.sin(az),0));tangent=Vector((-axis.y,axis.x,0))
    first=Vector(SITE)+axis*3090.87-tangent*13.32+Vector((0,0,223.70))
    # The four shafts, hood and regulator constrain this fixed, level view.
    yaw,pitch=RAD(1.193),RAD(13.554)
    gaze=(-axis*math.cos(yaw)+tangent*math.sin(yaw))*math.cos(pitch)+Vector((0,0,math.sin(pitch)))
    detail.rotation_euler=gaze.to_track_quat('-Z','Y').to_euler()
    animate(detail,'location',[(detail_cut,first),(90,first+tangent*0.8)])
    scene.timeline_markers.new('Fan gallery and exhaust manifolds',frame=detail_cut*90+1).camera=detail
