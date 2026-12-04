"""Three-dimensional exterior plant and maintenance equipment for the reactor."""
import math
import random

from geometry import mesh_data, TAU, RAD, animate

INTAKE_AZIMUTHS=(21,87,148,213,249,307)
# Adjacent halls share a support at each shell seam. The two closely spaced
# southern halls use one journal assembly between their service galleries.
BRACE_SIDES={21:(1,),87:(1,),148:(1,),213:(),249:(-1,1),307:(1,)}


class Steelwork:
    """Batch fabricated sections by material while retaining their actual 3D hulls."""
    def __init__(self):
        self.parts={}

    def box(self,mat,az,r,y,z,length,width,height,tilt=0.0):
        verts,faces=self.parts.setdefault(mat,([],[]))
        base=len(verts)
        ca,sa=math.cos(az),math.sin(az)
        ct,st=math.cos(tilt),math.sin(tilt)
        for x0,y0,z0 in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                         (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]:
            dx=x0*length/2
            dz=z0*height/2
            x=r+dx*ct+dz*st
            yy=y+y0*width/2
            verts.append((ca*x-sa*yy,sa*x+ca*yy,z-dx*st+dz*ct))
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            faces.append(tuple(base+i for i in f))

    def finish(self,stage,root,palette):
        for key,(verts,faces) in self.parts.items():
            mesh=mesh_data('Batched structural sections · '+key,verts,faces)
            obj=stage.obj('Plant equipment · '+key,mesh,palette[key],parent=root)
            obj['physical_sections']=len(faces)//6


def intake_rotor():
    verts,faces=[],[]
    for blade in range(11):
        first=len(verts)
        for j in range(9):
            t=j/8
            radius=0.22+0.78*t
            angle=TAU*blade/11+0.62*t-0.22*t*t
            width=0.19+0.10*math.sin(t*math.pi)
            for thick in (-0.013,0.013):
                for edge in (-1,1):
                    a=angle+edge*width*0.5
                    verts.append((thick+edge*(0.15-0.09*t),radius*math.cos(a),radius*math.sin(a)))
            if j:
                a=first+(j-1)*4
                for k,l in ((0,1),(1,3),(3,2),(2,0)):
                    faces.append((a+k,a+l,a+l+4,a+k+4))
        faces.append(tuple(first+k for k in (0,2,3,1)))
        faces.append(tuple(first+32+k for k in (0,1,3,2)))
    return mesh_data('Pitched industrial impeller blades',verts,faces,True)


def bored_plate(name,cells):
    """Join machined through-bores at the shared edges of their rectangular cells."""
    verts,faces=[],[]

    def bore(left,right,low,high,y,z,radius):
        corners=[(v,w) for v in (left,right) for w in (low,high)]
        angles={TAU*i/64 for i in range(64)}
        angles.update(math.atan2(w-z,v-y)%TAU for v,w in corners)
        angles=sorted(angles)
        base=len(verts)
        for phi in angles:
            dy,dz=math.cos(phi),math.sin(phi)
            limits=[]
            if abs(dy)>1e-9:
                limits.append(((right if dy>0 else left)-y)/dy)
            if abs(dz)>1e-9:
                limits.append(((high if dz>0 else low)-z)/dz)
            edge=min(limits)
            for x,r in ((0,edge),(0,radius+0.045),(-0.07,radius),(-0.55,radius),(-0.55,edge)):
                verts.append((x,y+r*dy,z+r*dz))
        for i in range(len(angles)):
            a=base+5*i
            b=base+5*((i+1)%len(angles))
            for j in range(4):
                faces.append((a+j,b+j,b+j+1,a+j+1))
    for cell in cells:
        bore(*cell)
    return mesh_data(name,verts,faces)


def intake_bulkhead():
    cells=[]
    for i in range(4):
        left=-6.88+i*3.44
        cells.append((left,left+3.44,1.0,6.18,left+1.72,4.31,1.46))
    for i in range(12):
        left=-6.88+i*(13.76/12)
        cells.append((left,left+13.76/12,6.18,7.98,left+0.55,6.68+0.59*((i*7)%5)/4,
                      (0.23,0.31,0.21,0.30)[i%4]))
    return bored_plate('Recovery bulkhead · four bell mouths and twelve through-ports',cells)


def cast_frame(name,back,front,outer,opening):
    """A chamfered casting with a traversable opening and finished reveals."""
    from mathutils import Vector
    outer=[Vector(p) for p in outer]
    opening=[Vector(p) for p in opening]
    count=len(outer)
    verts=[];faces=[]
    for x,outline in ((back,outer),(front-0.12,outer),
                      (front,[p.lerp(q,0.065) for p,q in zip(outer,opening)]),
                      (front,[q.lerp(p,0.055) for p,q in zip(outer,opening)]),
                      (front-0.14,opening),(back,opening)):
        verts.extend((x,*p) for p in outline)
    for band in range(6):
        next_band=(band+1)%6
        for i in range(count):
            j=(i+1)%count
            faces.append((band*count+i,band*count+j,next_band*count+j,next_band*count+i))
    return mesh_data(name,verts,faces)


def oblong(left,right,bottom,top,corner):
    return [(left+corner,bottom),(right-corner,bottom),(right,bottom+corner),
            (right,top-corner),(right-corner,top),(left+corner,top),(left,top-corner),(left,bottom+corner)]


def drum_linkages(s,port,armour,m,regulator,link,sides):
    # Pivot journals sit against the curved shell. Each fork is open between
    # its two cheeks, exposing the return ram at this low camera angle.
    from mathutils import Matrix,Vector
    for side in sides:
        upper=Vector((31.2,side*17.4,20.4))
        middle=Vector((32.65,side*15.8,15.20))
        lower=Vector((33.9,side*14.25,10.9))
        for a,b in ((lower,middle),(middle,upper)):
            assembly=s.obj('Slotted pressure linkage',link,armour,(a+b)*0.5,port)
            span=b-a
            z=span.normalized();y=z.cross(Vector((1,0,0))).normalized();x=y.cross(z)
            assembly.rotation_euler=Matrix((x,y,z)).transposed().to_euler()
            assembly.scale.z=span.length/5.2
        s.bar('Hydraulic return body',lower+Vector((-0.45,side*0.52,0.2)),
              middle+Vector((-0.45,side*0.52,0.40)),0.34,m['dark'],port,seg=24)
        s.bar('Pressure rod',middle+Vector((-0.45,side*0.52,0.25)),
              upper+Vector((-0.45,side*0.52,-0.17)),0.20,m['silver'],port,seg=24)
        for pivot in (lower,middle,upper):
            xx,yy,zz=pivot
            s.box('Cast saddle under journal',(xx-1.52,yy,zz),(3.75,2.35,2.08),armour,0.24,port)
            s.tube('Trunnion bearing',(xx+0.16,yy,zz),1.03,1.44,armour,port,(0,math.pi/2,0),seg=48)
            s.ring('Journal lip seal',(xx+0.91,yy,zz),0.82,0.063,m['dark'],port,seg=48,rot=(0,math.pi/2,0))
            s.tube('Bearing inspection cover',(xx+0.99,yy,zz),0.68,0.16,armour,port,(0,math.pi/2,0),seg=12)
            for j in range(10):
                phi=TAU*j/10
                s.tube('Trunnion fastener',(xx+0.96,yy+0.87*math.cos(phi),zz+0.87*math.sin(phi)),
                       0.072,0.105,m['silver'],port,(0,math.pi/2,0),seg=6)
    s.obj('Regulator face · access through casting',regulator,armour,parent=port)


def cast_iron(inlet=False):
    """Metal, runoff and rime at metre scale on the exposed plant castings."""
    from materials import material
    mat,g=material('Inlet casting · rim deposits' if inlet else 'Pressure vessel · weathered iron')
    geometry=g.node('ShaderNodeNewGeometry')
    position=geometry.outputs['Position']
    co=g.vector('SCALE',position,0.029)
    scan=g.tile('rusty_painted_metal-Diffuse.jpg',co)
    patina=g.ramp(scan,[(0.005,(0.06,0.067,0.067)),(0.10,(0.18,0.188,0.174)),
                        (0.35,(0.32,0.33,0.29)),(0.72,(0.44,0.42,0.34))])
    patch=g.noise(position,0.010,4.8,0.67,0.46)
    runoff=g.noise(g.vector('MULTIPLY',position,(0.094,0.094,0.009)),1,4.2,0.68,0.38)
    grit=g.noise(position,0.22,3.4,0.63)
    marks=g.math('ADD',g.math('MULTIPLY',patch,0.60),g.math('MULTIPLY',runoff,0.40))
    normal=g.node('ShaderNodeSeparateXYZ')
    g.put(normal.inputs[0],geometry.outputs['Normal'])
    snow=g.math('ADD',marks,g.math('MULTIPLY',g.math('MAXIMUM',normal.outputs['Z'],0),0.31))
    if inlet:
        xyz=g.node('ShaderNodeSeparateXYZ')
        g.put(xyz.inputs[0],g.node('ShaderNodeTexCoord').outputs['Object'])
        py=g.math('SUBTRACT',g.math('MODULO',g.math('ADD',xyz.outputs['Y'],6.88),3.44),1.72)
        pz=g.math('SUBTRACT',xyz.outputs['Z'],4.31)
        radius=g.math('SQRT',g.math('ADD',g.math('MULTIPLY',py,py),g.math('MULTIPLY',pz,pz)))
        lip=g.ramp(g.math('ABSOLUTE',g.math('SUBTRACT',radius,1.59)),[(0,1),(0.19,0.80),(0.61,0)])
        snow=g.math('ADD',snow,g.math('MULTIPLY',lip,0.15))
    frost=g.ramp(snow,[(0.43,0),(0.51,0.025),(0.60,0.28),(0.69,0.77),(0.85,0.96)])
    paint=g.node('ShaderNodeMixRGB','Iron exposed between frozen runoff streaks')
    g.put(paint.inputs[0],frost)
    g.put(paint.inputs[1],g.vector('SCALE',patina,g.ramp(marks,[(0.27,0.36),(0.48,0.77),(0.67,1.0)])))
    g.put(paint.inputs[2],g.ramp(grit,[(0.22,(0.40,0.47,0.48)),(0.72,(0.84,0.86,0.80))]))
    fine=g.tile('rusty_painted_metal-Displacement.jpg',co,True)
    bump=g.node('ShaderNodeBump','Cast pits and granular deposits')
    bump.inputs['Distance'].default_value=0.14
    bump.inputs['Strength'].default_value=0.40
    g.put(bump.inputs['Height'],g.math('ADD',g.math('MULTIPLY',fine,0.65),g.math('MULTIPLY',grit,0.35)))
    bs=g.node('ShaderNodeBsdfPrincipled')
    g.put(bs.inputs['Base Color'],paint.outputs[0])
    g.put(bs.inputs['Normal'],bump.outputs[0])
    rough=g.ramp(g.tile('rusty_painted_metal-Rough.jpg',co,True),[(0,0.34),(0.85,0.62)])
    g.put(bs.inputs['Roughness'],g.math('ADD',rough,g.math('MULTIPLY',frost,0.26)))
    g.put(bs.inputs['Metallic'],g.math('MULTIPLY',0.58,g.math('SUBTRACT',1,frost)))
    g.finish(bs.outputs[0])
    return mat


def casing_courses(s,root,m,kit,armour):
    """Curved pressure plates with recessed expansion joints around the drum."""
    courses=(
        ((32.15,11.80),(33.46,11.86),(33.67,12.17),(33.50,14.42),
         (33.25,14.67),(33.12,14.84),(32.03,14.72),(31.92,12.13)),
        ((29.68,15.97),(32.25,16.03),(32.49,16.25),(32.19,18.16),
         (31.77,20.18),(31.34,20.51),(29.35,20.33),(29.35,16.12)))
    count=40
    for band,profile in enumerate(courses):
        verts,faces=[],[]
        for j in range(7):
            th=(j/6-0.5)*TAU/count*0.977
            for r,z in profile:
                verts.append((r*math.cos(th),r*math.sin(th),z))
        n=len(profile)
        for j in range(6):
            for k in range(n):
                l=(k+1)%n
                faces.append((j*n+k,(j+1)*n+k,(j+1)*n+l,j*n+l))
        faces.extend((tuple(range(n-1,-1,-1)),tuple(6*n+k for k in range(n))))
        mesh=mesh_data('Rolled and chamfered pressure shell',verts,faces)
        for j in range(count):
            az=TAU*(j+0.5*band)/count
            s.obj('Segmented drum cladding',mesh,armour,parent=root,rot=(0,0,az))
            r,z=(33.51,13.97) if band==0 else (32.00,18.92)
            for y in (-1.70,0,1.70):
                kit.box('dark',az,r+0.05,y,z,0.12,0.13,1.18,0.10)
                kit.box('silver',az,r+0.12,y,z-0.46,0.15,0.26,0.12)
            kit.box('silver',az,r+0.19,0,z+0.85,0.23,4.71,0.10)
            for rail_y in (-1.94,-1.30,-0.66,0,0.66,1.30,1.94):
                kit.box('carbon',az,r+0.16,rail_y,z+0.70,0.16,0.15,0.28,0.15)
            if band==0:
                for slit in range(14):
                    yy=(slit-6.5)*0.33
                    kit.box('weathered decking',az,32.23,yy,15.41,0.39,0.096,0.79,0.20)
                for yy in (-1.91,0,1.91):
                    kit.box('carbon',az,32.40,yy,15.02,0.38,0.24,0.14)
    s.turning('Dark flanged backing between pressure courses',(0,0,0),
              ((30.8,14.87),(32.13,15.05),(32.05,15.55),(31.86,15.96),(30.7,16.16)),
              m['dark'],root,seg=240)


def bent_pipe(s,name,points,radius,metal,parent):
    """Sweep one continuous pressure line with round bends between its straight runs."""
    import bpy
    from mathutils import Vector
    path=[Vector(p) for p in points]
    centres=[path[0]]
    for i,corner in enumerate(path[1:-1],1):
        inlet=path[i-1]-corner
        outlet=path[i+1]-corner
        tangent=min(2.6*radius,inlet.length*0.42,outlet.length*0.42)
        start=corner+tangent*inlet.normalized()
        end=corner+tangent*outlet.normalized()
        for step in range(7):
            t=step/6
            centres.append((1-t)**2*start+2*(1-t)*t*corner+t*t*end)
    centres.append(path[-1])
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='3D'
    curve.bevel_depth=radius
    curve.bevel_resolution=3
    curve.use_fill_caps=True
    tube=curve.splines.new('POLY')
    tube.points.add(len(centres)-1)
    for point,centre in zip(tube.points,centres):
        point.co=(*centre,1)
    s.obj(name,curve,metal,parent=parent)


def shoulder_manifolds(s,port,az,m,armour,kit):
    """Pipe racks and accessible expansion loops above the two drum courses."""
    for side in (-1,1):
        inner,outer=3.32,10.72
        for j in range(4):
            y=inner+j*(outer-inner)/3
            # Mount the rack feet on the circular pressure shell.
            back=math.sqrt(31.2**2-y*y)-0.23
            s.bar('Pipe rack cantilever strut',(back,side*y,19.56),(31.90,side*y,21.02),
                  0.085,m['dark'],port)
            kit.box('weathered decking',az,31.40,side*y,21.04,1.43,0.26,0.20)
            kit.box('silver',az,32.02,side*y,21.80,0.15,0.15,1.55)
            if j<3:
                next_y=inner+(j+1)*(outer-inner)/3
                for low,high in ((21.19,22.49),(22.49,21.19)):
                    s.bar('Upper gallery lattice web',(32.05,side*y,low),(32.05,side*next_y,high),
                          0.094,m['silver'],port,seg=8)
        for z in (21.13,22.54):
            kit.box('weathered decking',az,32.00,side*(inner+outer)/2,z,0.24,outer-inner+0.29,0.20)
        for j,radius in enumerate((0.19,0.15,0.12)):
            x,z=31.48-j*0.30,21.32+j*0.38
            start,end=side*(inner+0.27),side*(outer-0.20)
            bent_pipe(s,'Flanged pressure equalising line',[(29.45,start,z+0.90),
                      (x,start,z+0.90),(x,start,z),(x,end,z),(x,end,19.81),(28.72,end,19.81)],
                      radius,m['silver'] if j==1 else armour,port)
            for y in (inner+1.16,outer-1.24):
                s.tube('Pipe union flange',(x,side*y,z),radius*1.55,0.12,m['dark'],port,
                       (math.pi/2,0,0),seg=20)
        # Return lines enter the two sides of the regulator behind its front casting.
        for j in range(3):
            y=side*(3.25+j*0.22)
            bent_pipe(s,'Regulator service return',[(32.1,y,21.52),(34.75,y,21.52),
                      (34.75,y,12.12+j*0.27),(34.75,side*4.49,12.12+j*0.27),
                      (32.18,side*4.49,12.12+j*0.27)],0.086,m['silver'],port)
        for z in (13.55,15.96,18.37,20.78):
            kit.box('carbon',az,34.72,side*3.50,z,0.31,0.97,0.13)


def apron_relief_header(s,port,depth,m,vent,vapour):
    # The relief line from the transverse header feeds two open vent pipes.
    from mathutils import Vector
    for side in (-1,1):
        x,y=depth+4.20,side*8.15
        s.box('Apron valve pedestal',(x,y,0.79),(1.42,1.31,1.30),m['dark'],0.09,port)
        s.obj('Open ground relief valve',vent,m['silver'],(x,y,1.40),port)
        for z in (1.56,2.00):
            s.ring('Vent barrel flange',(x,y,z),0.33,0.051,m['dark'],port,seg=32)
        bent_pipe(s,'Blowdown header branch',[(depth+7.10,y,1.40),(x+0.89,y,1.40),
                  (x+0.89,y,1.69),(x,y,1.69)],0.16,m['primer'],port)
        # The discharge head sends the first jet out over the open apron.
        # The roof exhausts above it continue to follow the valley wind.
        heading=side*RAD(60)
        lip=Vector((x+0.55*math.cos(heading),y+0.55*math.sin(heading),2.54))
        base=Vector((x,y,2.23))
        neck=s.obj('Open angled relief diffuser',vent,m['dark'],base,port)
        neck.rotation_euler=(lip-base).to_track_quat('Z','Y').to_euler()
        neck.scale=(0.81,0.81,(lip-base).length/0.92)
        length,height=13.1,4.0
        s.box('Apron relief plume',(lip[0]+length/2*math.cos(heading),lip[1]+length/2*math.sin(heading),
              lip[2]+0.40*height),(length,7.4,height),vapour,0,port,(0,0,heading))


def recovery_works(s,root,m,kit):
    from materials import pbr
    from cloudscape import stack_vapour
    from lift_steel import service_grate
    fan=intake_rotor()
    plate=intake_bulkhead()
    cheeks={columns:bored_plate('Cheek vents · two rows of cast openings',[
        (8.16+i*1.19,9.35+i*1.19,1.51+j*1.28,2.79+j*1.28,
         8.71+i*1.19,2.15+j*1.28,0.22 if (i+j)%3 else 0.28) for j in range(2) for i in range(columns)])
        for columns in (2,5)}
    regulator=cast_frame('Regulator casting with maintenance opening',34.64,35.47,
                         oblong(-2.98,2.98,12.34,21.24,0.44),oblong(-1.06,1.06,14.20,18.95,0.30))
    link=cast_frame('Pressure link with bored web',-0.36,0.48,
                    oblong(-1.12,1.12,-2.60,2.60,0.48),oblong(-0.49,0.49,-1.61,1.61,0.36))
    vent_vertices=[(r*math.cos(TAU*j/32),r*math.sin(TAU*j/32),z)
                   for r,z in ((0.32,0),(0.32,0.92),(0.25,0.92),(0.25,0)) for j in range(32)]
    vent_faces=[(k*32+j,k*32+(j+1)%32,(k+1)*32+(j+1)%32,(k+1)*32+j)
                for k in range(3) for j in range(32)]
    vent=mesh_data('Blowdown pipe · open wall and lip',vent_vertices,vent_faces,True)
    armour,face_metal=cast_iron(),cast_iron(inlet=True)
    casing_courses(s,root,m,kit,armour)
    rng=random.Random(81397)
    ice=pbr('Rime on the intake lips',(0.54,0.68,0.75),0.03,0.37)
    ice_bs=next(n for n in ice.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    ice_bs.inputs['IOR'].default_value=1.31
    ice_bs.inputs['Transmission Weight'].default_value=0.26
    # Each hood is open at its front and bottom. The complete fan and the
    # suction duct sit behind the faceted rim and cast their own shadows.
    for sector,degrees in enumerate(INTAKE_AZIMUTHS):
        a=RAD(degrees)
        depth=40.0 if sector%2 else 38.1
        port=s.group('Heat-recovery intake hall',parent=root,rot=(0,0,a))
        roof=8.60
        front=depth-0.65
        rear=depth-6.10
        contour=[(-7.85,0.6),(-7.82,roof-1.0),(-7.15,roof),(6.97,roof),
                 (7.80,roof-0.92),(7.92,0.6)]
        verts=[]
        for x,dy,dz in ((front,0,0),(front,0.32,-0.36),(rear,0.55,-0.8),(rear,0.87,-1.18)):
            for y,z in contour:
                verts.append((x,y-math.copysign(dy,y),z+dz))
        faces=[]
        for j in range(5):
            for lo,hi in ((0,6),(0,12),(6,18),(12,18)):
                faces.append((lo+j,lo+j+1,hi+j+1,hi+j))
        for k in (0,5):
            faces.append((k,k+6,k+18,k+12))
        s.obj('Bent armour shell · open intake',mesh_data('Intake plate',verts,faces),armour,parent=port)
        # The roof falls toward its rear edge. Plate laps, drip flashing and
        # their retaining cleats follow that plane instead of floating above it.
        panel_depth=(front-rear)/7
        for row in range(7):
            xx=rear+(row+0.5)*panel_depth
            zz=roof-0.8+0.8*(xx-rear)/(front-rear)
            for col in range(14):
                yy=-6.55+col*0.915
                kit.box('frost' if (col+3*row+sector)%7 else 'silver',a,xx,yy,zz+0.06,
                        panel_depth-0.012,0.899,0.073,-math.atan2(0.8,front-rear))
        for j in range(28):
            yy=-6.79+j*0.468
            kit.box('dark',a,front+0.02,yy,roof-0.15,0.052,0.024,0.27)
            kit.box('silver',a,front+0.05,yy,roof-0.07,0.054,0.082,0.034)
        # An open annular exhaust riser connects the animated vapour to the
        # physical roof. The zero-density inlet is centred on its bore.
        stack_x,stack_y,lip=depth-2.65,-5.1,roof+0.66
        sv=[];sf=[];segments=40
        for radius,height in ((0.31,roof-0.80),(0.31,lip),(0.246,lip),(0.246,roof-0.80)):
            for k in range(segments):
                phase=TAU*k/segments
                sv.append((stack_x+radius*math.cos(phase),stack_y+radius*math.sin(phase),height))
        for k in range(segments):
            nxt=(k+1)%segments
            for row in range(3):
                sf.append((row*segments+k,row*segments+nxt,(row+1)*segments+nxt,(row+1)*segments+k))
        s.obj('Roof exhaust · open cast riser',mesh_data('Hollow outlet',sv,sf,True),m['dark'],parent=port)
        for h in (roof-0.29,roof+0.27):
            s.ring('Exhaust pipe flange',(stack_x,stack_y,h),0.35,0.055,m['silver'],port,seg=40)
        # All six outlets share the environmental wind in world space.
        yaw=0.35-a
        s.box('Extraction exhaust · advected steam',(stack_x+4.9*math.cos(yaw),stack_y+4.9*math.sin(yaw),lip+1.48),
              (9.8,5.2,3.7),stack_vapour(),0,port,(0,0,yaw))
        apron_relief_header(s,port,depth,m,vent,stack_vapour(apron=True))
        s.box('Fan plenum rear wall',(depth-3.62,0,4.5),(0.45,14.1,8.2),m['carbon'],0.12,port)
        s.obj('Machined inlet bulkhead',plate,face_metal,(depth-1.4,0,0),port)
        s.box('Upper return above the inlet bulkhead',(depth-1.73,0,8.14),
              (0.67,14.35,0.57),armour,0.06,port)
        for j,y in enumerate((-5.16,-1.72,1.72,5.16)):
            z,radius=4.31,1.41
            hub=(depth-2.22,y,z)
            phase=rng.random()
            rotor=s.obj('Forced-draft impeller',fan,m['silver'],hub,port,rot=(phase,0,0))
            rotor.scale=(radius,)*3
            animate(rotor,'rotation_euler',[(72,(phase,0,0)),(90,(phase+3.6+j*0.42,0,0))],linear=True)
            s.ring('Cast intake bell',(depth-1.36,y,z),1.54,0.119,armour,port,seg=64,rot=(0,math.pi/2,0))
            s.tube('Impeller shaft',(depth-1.91,y,z),0.35,0.58,m['dark'],port,(0,math.pi/2,0),seg=32)
            for k in range(8):
                angle=k*TAU/8
                c,h=math.cos(angle),math.sin(angle)
                s.bar('Intake stator vane',(depth-1.65,y+0.33*c,z+0.33*h),
                      (depth-1.77,y+1.45*c,z+1.45*h),0.062,m['dark'],port,seg=8)
                s.tube('Bell-mouth retainer',(depth-1.21,y+1.56*c,z+1.56*h),
                       0.072,0.091,m['silver'],port,(0,math.pi/2,0),seg=6)
        verts=[];faces=[]
        for k in range(295):
            yy=rng.uniform(-7.0,6.85)
            height=rng.uniform(0.09,0.61)*(0.84+0.28*math.sin(yy*5.5))
            rr=0.020+rng.random()*0.057;base=len(verts);xx=front+0.053+rng.uniform(-0.021,0.033)
            for j in range(5):
                th=TAU*j/5;verts.append((xx+rr*math.cos(th),yy+rr*math.sin(th),roof-0.075))
            verts.append((xx-0.08*height,yy+0.13*height,roof-0.075-height))
            faces.extend((base+j,base+5,base+(j+1)%5) for j in range(5))
        s.obj('Frozen runoff under the hood lip',mesh_data('Tapered runoff ice',verts,faces),ice,parent=port)
        drum_linkages(s,port,armour,m,regulator,link,BRACE_SIDES[degrees])
        shoulder_manifolds(s,port,a,m,armour,kit)
        # The inspection galleries slope down toward the service apron. Their
        # trussed undersides and stair stringers remain visible below the decks.
        for side in (-1,1):
            y=side*2.18
            for j in range(8):
                x=depth+2.30+j*0.68
                top=3.84-0.19*j
                for panel in (-0.77,0.77):
                    deck=s.obj('Inclined maintenance grating',service_grate(),armour,
                               (x,y+panel,top),port,(0,0.274,0))
                    deck.scale=(0.69/3.56,1.50/2.43,1)
                kit.box('dark',a,x,y,top-0.19,0.23,3.12,0.31)
                for rail in (-1.47,1.47):
                    kit.box('silver',a,x,y+rail,top-0.18,0.72,0.105,0.20,0.274)
                    kit.box('dark',a,x,y+rail,top-0.85,0.71,0.098,0.16,0.274)
                    kit.box('silver',a,x,y+rail,top-0.51,0.87,0.078,0.091,0.92)
                if j%2==0:
                    kit.box('carbon',a,x,y,top-0.86,0.11,3.45,0.13)
                    kit.box('silver',a,x,y+side*1.47,(top-1.37)/2,0.18,0.18,top-1.37)
            for j in range(21):
                x=depth+3+j*0.34
                kit.box('silver',a,x,side*0.26,3.72-0.075*j,0.32,0.46,0.075)
        # Relief housings rise from the curved drum. An access frame fronts
        # each recessed actuator, with service pipes returning into the shell.
        s.box('Pressure regulator recessed back',(33.04,0,16.84),(1.74,5.57,9.47),
              m['dark'],0.17,port,(0,-0.10,0))
        for side in (-1,1):
            s.box('Regulator cast cheek',(34.02,side*3.05,16.90),(1.97,0.61,10.17),
                  armour,0.24,port,(0,-0.10,0))
            s.bar('Regulator return pipe',(34.60,side*2.02,12.25),(34.06,side*2.02,21.82),0.13,m['silver'],port)
            for j in range(8):
                kit.box('silver',a,35.42,side*2.80,12.97+j*1.06,0.19,0.53,0.071)
                kit.box('carbon',a,35.49,side*1.80,13.41+j*0.92,0.11,0.67,0.084)
        s.box('Regulator overhead lintel',(34.18,0,21.80),(2.48,6.91,0.75),armour,0.11,port)
        s.box('Ram drive enclosure',(32.85,0,23.37),(2.55,5.72,2.84),m['dark'],0.19,port)
        for side in (-1,1):
            s.box('Drive casing cheek',(33.40,side*2.85,23.44),(2.23,0.39,2.91),armour,0.13,port)
        for j in range(11):
            kit.box('weathered decking',a,34.20,(j-5)*0.39,23.63,0.14,0.093,1.59)
        s.box('Regulator plinth',(34.23,0,11.73),(2.42,6.45,0.64),armour,0.14,port)
        for z in (9.71,11.39):
            kit.box('weathered decking',a,34.65,0,z,1.5,6.95,0.16)
        for j in range(4):
            left=-3.35+j*1.675
            s.bar('Access bay cross-brace',(35.34,left,9.77),(35.34,left+1.675,11.34),
                  0.065,m['silver'],port,seg=8)
            s.bar('Access bay cross-brace',(35.23,left,11.34),(35.23,left+1.675,9.77),
                  0.065,m['dark'],port,seg=8)
            kit.box('weathered decking',a,35.32,left,10.56,0.15,0.13,1.64)
        s.bar('Central hydraulic cylinder',(34.48,0,12.66),(34.30,0,16.40),0.43,m['dark'],port,seg=32)
        s.bar('Exposed hydraulic piston',(34.30,0,16.40),(34.03,0,20.82),0.24,m['silver'],port,seg=32)
        for j in range(4):
            z=13.25+j*1.63
            x=34.81-j*0.08
            s.bar('Actuator frame diagonal',(x,-1.61,z),(x-0.14,1.61,z+1.28),
                  0.11,m['dark'],port,seg=8)
            s.bar('Actuator frame diagonal',(x,1.61,z),(x-0.14,-1.61,z+1.28),
                  0.11,m['silver'],port,seg=8)
        # A connected pipe gallery crosses the foreground below the fans.
        # The live header, flange collars and grated service walk are distinct
        # structures so they overlap and cast shadows at the ground camera.
        for j in range(4):
            x=depth+7.1+j*0.52
            z=1.40 if j==0 else 3.22+j*0.12
            spans=((-9.9,9.9),) if j==0 else ((-9.9,-4.44),(4.44,9.9))
            pipe=m['primer'] if j==0 else m['silver']
            radius=0.20 if j==0 else 0.13
            for left,right in spans:
                s.bar('Recovery manifold header',(x,left,z),(x,right,z),radius,pipe,port,seg=16)
                for yy in (left+0.41,right-0.48):
                    s.tube('Header flange',(x,yy,z),radius*1.43,0.12,m['dark'],port,(math.pi/2,0,0),seg=24)
            if j:
                for side in (-1,1):
                    s.bar('Manifold drop',(x,side*4.44,z),(x-0.67,side*4.25,1.55),radius,pipe,port,seg=16)
                    s.ball('Manifold elbow',(x,side*4.44,z),(radius,)*3,pipe,port,seg=20,rings=10)
        for j in range(36):
            yy=-9.7+j*0.55
            kit.box('silver',a,depth+6.13,yy,3.07,1.2,0.15,0.10)
            if j%3==0:
                kit.box('dark',a,depth+6.74,yy,3.43,0.046,0.048,0.79)
                kit.box('carbon',a,depth+8.0,yy,2.99,2.6,0.17,0.16)
        for z in (3.43,3.79):
            s.bar('Manifold walkway rail',(depth+6.75,-9.7,z),(depth+6.75,9.5,z),0.025,armour,port,seg=8)
        for side in (-1,1):
            # The cheek ducts have their own open mouth and a sloping roof.
            # Louvres stop against the roof instead of continuing through it.
            # The shorter cheek in the narrow southern interbay leaves a
            # clear service corridor alongside the neighbouring hall.
            compact=degrees==213 and side==1
            width=0.42 if compact else 1.0
            profile=((7.96,0.7),(7.96,7.76),(10.58,7.76),(16.0,2.10),(16.0,0.7))
            vertices=[]
            for x,inner in ((front-0.18,False),(front-0.18,True),(rear,False),(rear,True)):
                for j,(y,z) in enumerate(profile):
                    dy=(0.19,0.19,-0.08,-0.18,-0.18)[j] if inner else 0
                    vertices.append((x,side*(7.96+(y-7.96)*width+dy),z-(0.25 if inner else 0)))
            faces=[]
            for j in range(4):
                for i,k in ((0,5),(0,10),(5,15),(10,15)):
                    faces.append((i+j,i+j+1,k+j+1,k+j))
            faces.extend(((0,5,15,10),(4,14,19,9)))
            s.obj('Sloping cheek duct',mesh_data('Bent cheek flashing',vertices,faces),
                  armour,parent=port)
            mouth=s.obj('Perforated lower cheek intake',cheeks[2 if compact else 5],armour,(front-0.48,0,0),port)
            mouth.scale.y=side
            for j in range(14):
                z=4.22+j*0.24
                end=7.96+(min(15.64,10.48+(7.59-z)*0.95)-7.96)*width
                kit.box('weathered decking',a,front-0.55,side*(end+8.14)/2,z,0.28,end-8.14,0.10,0.29)
            s.box('Cheek duct interior',(rear-0.19,side*(7.96+3.1*width),3.59),
                  (0.33,6.28*width,5.6),m['carbon'],0.08,port)
    return armour


def yard_floor(root,az,r,y,length,width):
    from terrain import ground_height
    ca,sa=math.cos(az),math.sin(az)
    heights=[]
    for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1),(0,0)):
        x=r+dx*(length+0.30)*0.5;v=y+dy*(width+0.30)*0.5
        wx=root.location.x+root.scale.x*(ca*x-sa*v)
        wy=root.location.y+root.scale.y*(sa*x+ca*v)
        heights.append((ground_height(wx,wy)-root.location.z)/root.scale.z)
    return min(heights)-0.06,max(heights)+0.045


def haul_roads(stage,root):
    from terrain import ground_height
    from materials import pbr
    cx,cy=root.location.x,root.location.y
    verts=[];faces=[];slots=[]
    def ribbon(points,width):
        base=len(verts)
        # Cut snow banks, dark wheel paths and a packed centre crown.
        section=[(-0.57,0.65),(-0.49,0.29),(-0.32,0.26),(-0.19,0.31),(0.19,0.31),(0.32,0.26),(0.49,0.29),(0.57,0.65)]
        for x,y,nx,ny in points:
            for offset,raise_m in section:
                px=x+nx*width*offset;py=y+ny*width*offset
                verts.append((px,py,ground_height(px,py)+raise_m))
        for j in range(len(points)-1):
            for k,slot in enumerate((0,1,2,1,2,1,0)):
                i=base+j*len(section)+k
                faces.append((i,i+1,i+1+len(section),i+len(section)));slots.append(slot)
    for k in range(12):
        a=TAU*(k+0.25)/12;ca,sa=math.cos(a),math.sin(a)
        points=[(cx+ca*r+sa*210,cy+sa*r-ca*210,sa,-ca) for r in range(1950,3530,13)]
        ribbon(points,20)
    for radius in (2460,3200):
        points=[]
        for i in range(1081):
            a=TAU*i/1080;c,s=math.cos(a),math.sin(a)
            points.append((cx+radius*c,cy+radius*s,c,s))
        ribbon(points,24)
    mesh=mesh_data('Graded haul roads · fitted to surveyed ground',verts,faces)
    for name,colour,roughness in [('Compacted snow shoulder',(0.60,0.69,0.74),0.83),
                                  ('Service road · grit and ice',(0.20,0.24,0.25),0.76),
                                  ('Wet wheel paths',(0.058,0.068,0.072),0.56)]:
        mesh.materials.append(pbr(name,colour,0.0,roughness))
    mesh.polygons.foreach_set('material_index',slots)
    stage.obj('Reactor service roads and wheel tracks',mesh)


def reactor_plant(s,root,m):
    rng=random.Random(91820)
    kit=Steelwork()
    casting=recovery_works(s,root,m,kit)
    for k in range(12):
        a=TAU*(k+0.25)/12
        taper=0.67 if k%3==1 else 1.0
        separation=min(abs(math.remainder(a-RAD(angle),TAU)) for angle in INTAKE_AZIMUTHS)
        # At an intake, the tracks terminate on the regulator's upper crosshead.
        # Elsewhere they extend down to the sloping outer deck.
        above_intake=separation<RAD(11)
        # Multi-storey service spines rise to the nozzle. Internal gaps between
        # their twin pitched decks expose the transverse support structure.
        for side in (-1,1):
            for j in range(7 if above_intake else 10):
                r=10.7+2.62*j
                top=39.5-1.05*(r-10.7)
                width=taper*(1.46+0.10*j)
                y=side*(0.81+width/2)
                kit.box('dark',a,r,y,top-1.39,4.5,width+0.45,3.05,0.81)
                kit.box('hull' if (j+k)%4 else 'primer',a,r,y,top+0.16,
                        3.63,width,0.35,0.81)
                kit.box('silver',a,r,y+side*(width/2+0.14),top+0.02,
                        3.87,0.17,0.62,0.81)
                for p in range(5):
                    kit.box('carbon',a,r+(p-2)*0.41,y,top+0.50-(p-2)*0.43,
                            0.135,width*0.80,0.08,0.81)
                # An open-sided heat exchanger sits proud of the armour; its
                # louvres are visible at a grazing angle from the lift.
                if (j+k+int(side))%3!=0:
                    base=top+0.86
                    kit.box('carbon',a,r,y,base,1.62,width*0.83,0.64,0.81)
                    for fin in range(6):
                        dr=(fin-2.5)*0.21
                        kit.box('silver',a,r+dr,y,base+0.55-dr*1.04,
                                0.085,width*0.88,0.20,0.81)
                    for edge in (-1,1):
                        kit.box('hull',a,r,y+edge*width*0.46,base+0.45,1.95,0.12,0.30,0.81)
                if j%3==1:
                    kit.box('orange',a,r,y-side*width*0.34,top+0.39,2.7,0.075,0.10,0.81)
                if j%2==0:
                    kit.box('silver',a,r,0,top-1.13,0.31,2.65,0.35)
            # Fabricated lift tracks, bridge abutments and associated ducts.
            for j in range(6 if above_intake else 9):
                r=16+j*2.28
                z=37-(r-10.7)*1.05
                kit.box('silver',a,r,side*0.52,z+2.33,3.16,0.10,0.13,0.81)
                kit.box('carbon',a,r,side*0.50,z+2.04,0.25,0.79,0.25)
        # Satellite boiler and switchgear houses break up the sloping mass.
        r=24.2 if k%3 else 29.6
        for j in range(6):
            yy=(j-2.5)*1.06
            top=9.5+(j%3)*0.37
            kit.box('silver' if j%4 else 'primer',a,r+6.0,yy,top,
                    5.35,0.93,4.7)
            for n in range(7):
                kit.box('carbon',a,r+8.72,yy,top+(n-3)*0.50,0.18,0.79,0.18)
            kit.box('hull',a,r+6.0,yy,top+2.46,5.71,1.01,0.21)
        # Large twin tunnel mouths have lintels, recessed floors and separate bulkheads.
        if separation>RAD(15):
            for side in (-1,1):
                yy=side*3.3
                kit.box('dark',a,36.4,yy,6.8,9.2,6.25,1.15)
                kit.box('silver',a,40.8,yy,7.27,1.37,6.7,0.75)
                kit.box('carbon',a,32.5,yy,3.40,0.63,5.82,5.48)
                for edge in (-1,1):
                    kit.box('hull',a,37.1,yy+edge*2.94,3.32,7.9,0.65,6.35)
                for j in range(5):
                    kit.box('warm',a,34+j*1.43,yy+2.62,5.47,0.35,0.12,0.19)
        # Independent utility blocks, perimeter access roads and cast shadows.
        for j in range(13):
            rr=rng.uniform(43.5,61.0)
            yy=rng.uniform(-8.4,8.4)
            d,w,h=rng.uniform(1.4,4.5),rng.uniform(0.72,2.26),rng.uniform(0.55,2.55)
            bottom,floor=yard_floor(root,a,rr,yy,d,w)
            kit.box('frost',a,rr,yy,(bottom+floor)/2,d+0.30,w+0.30,floor-bottom)
            kit.box('dark',a,rr,yy,floor+h/2,d,w,h)
            kit.box('hull' if j%4 else 'silver',a,rr,yy,floor+h+0.10,d+0.20,w+0.15,0.19)
            for n in range(3):
                kit.box('carbon',a,rr+(n-1)*d*0.26,yy,floor+h+0.30,0.32,w*0.64,0.17)
    for tier,(radius,z) in enumerate([(35.5,7.6),(28.3,13.1),(19,20.1)]):
        for k in range(8):
            az=TAU*(k+0.5)/8
            for j in range(33):
                y=(j-16)*radius*0.0205
                height=rng.uniform(0.42,1.46)
                rr=radius+rng.uniform(-1.0,1.3)
                length=rng.uniform(0.53,1.71)
                theta=az+math.atan2(y,rr)
                if tier==0 and any(abs(math.remainder(theta-RAD(a),TAU))<RAD(13) for a in INTAKE_AZIMUTHS):
                    continue
                kit.box('silver' if j%4 else 'primer',az,rr,y,z+height/2,
                        length,radius*0.0157,height)
                if j%5==k%5:
                    kit.box('warm',az,rr+0.78,y,z+0.29,0.06,0.24,0.065)
    # Discontinuous annular workshops occupy different levels of the frame.
    # The decks have depth, independently open fronts, roof plant, and rails.
    bearings=[RAD(az+25.9*side) for az,sides in BRACE_SIDES.items() for side in sides]
    for level,z in enumerate((13.6,20.2,26.9,32.4)):
        rad=10.7+(39.5-z)/1.05+1.9
        for k in range(36):
            # Production levels connect workshops in sectors. Broad open
            # sectors expose pressure drums, pipes and radial lifting arms.
            if ((k//3+2*level)%7 in (0,1,5) or (k+level)%11==4):
                continue
            az=TAU*k/36
            if level<2 and any(abs(math.remainder(az-bearing,TAU))<RAD(7.5) for bearing in bearings):
                continue
            width=TAU*rad/36*0.94
            kit.box('silver',az,rad,0,z,2.7,width,0.40)
            kit.box('carbon',az,rad-0.83,0,z+0.8,0.49,width*0.95,1.4)
            kit.box('frost' if (k+level)%5 else 'primer',az,rad-0.12,0,z+1.51,2.25,width,0.20)
            for side in (-1,1):
                kit.box('silver',az,rad+0.76,side*width*0.45,z+0.73,0.18,0.15,1.42)
                kit.box('silver',az,rad+1.40,side*width*0.43,z+0.55,0.06,0.07,0.81)
            kit.box('dark',az,rad+1.40,0,z+0.94,0.055,width,0.07)
            for j in (-1,0,1):
                kit.box('warm' if (k+level+j)%4 else 'cold',az,rad-0.54,j*width*0.25,
                        z+0.80,0.08,width*0.15,0.16)
            if k%3:
                kit.box('dark',az,rad-0.46,0,z+1.93,0.92,width*0.40,0.71)
    kit.finish(s,root,{**m,'weathered decking':casting})
    haul_roads(s,root)


def lift_hardware(stage,frame,m):
    kit=Steelwork()
    # The sixteen flat panel faces lie at local x = 15.42 m. Each strap
    # seats into one panel face and both studs pass through the strap.
    for k in range(16):
        az=TAU*k/16
        for y in (-1.77,-0.77,0.77,1.77):
            kit.box('silver',az,15.455,y,0.12,0.12,0.113,0.66)
            for z in (-0.105,0.345):
                kit.box('carbon',az,15.535,y,z,0.080,0.080,0.085)
        if k%4==1:
            kit.box('dark',az,15.48,0,0.09,0.20,1.5,0.52)
            kit.box('primer',az,15.78,0,0.09,0.64,1.38,0.48)
            for i in range(7):
                kit.box('silver',az,16.115,(i-3)*0.16,0.09,0.085,0.07,0.37)
    kit.finish(stage,frame,m)
