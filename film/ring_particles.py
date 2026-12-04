"""A resolved patch of real, shadow-casting water-ice bodies in the A ring."""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector,noise

from geometry import animate
from materials import material
from ring_volume import RESOLVED_OUTER_M,far_fraction,finish_icy_volume,observed_optics


def wakes(x,y):
    # The Cassini occultations constrain elongated wakes with characteristic
    # spacing of tens of metres. Realisations here use a 46 m wavelength.
    across=.4226*x+.9063*y
    along=.9063*x-.4226*y
    phase=math.tau*across/46+.72*np.sin(along/83)+.24*np.sin(along/23)
    return (.5+.5*np.cos(phase))**3


def resolved_field(rng):
    near=280*rng.random(224000)**.68
    far=280*np.exp(rng.random(344000)*math.log(RESOLVED_OUTER_M/280))
    distance=np.r_[near,far]
    angle=rng.uniform(0,math.tau,len(distance))
    x,y=distance*np.cos(angle),distance*np.sin(angle)
    crest=wakes(x,y)
    taper=np.clip((RESOLVED_OUTER_M-distance)/(RESOLVED_OUTER_M*.25),0,1)
    keep=rng.random(len(x))<(.20+.80*crest)*taper
    z=rng.normal(0,.40+.44*crest[keep])
    xyz=np.column_stack((x[keep],y[keep],np.clip(z,-2.35,2.35)))
    # At native resolution the lower size limit in the distant field subtends
    # about one pixel in diameter. Smaller grains feed the scattering volume.
    minimum=np.maximum(.105,distance[keep]/2600)
    radius=np.minimum(1.85,minimum*(1-rng.random(len(xyz)))**-.51)
    return xyz,radius


def interparticle_medium(stage,cloud,library,point,radius):
    mat,g=material('Unresolved icy grains · measured column in the A ring')
    mat.volume_intersection_method='ACCURATE'
    mat.cycles.volume_step_rate=.12
    parent=bpy.data.objects['Saturn and its rings']
    _,_,_,tau,ice=observed_optics(g,parent)
    co=g.node('ShaderNodeTexCoord').outputs['Object']
    axis=g.node('ShaderNodeSeparateXYZ')
    g.put(axis.inputs[0],co)
    z=axis.outputs['Z']
    across=g.vector('DOT_PRODUCT',co,(.4226,.9063,0))
    along=g.vector('DOT_PRODUCT',co,(.9063,-.4226,0))
    phase=g.math('ADD',g.math('MULTIPLY',math.tau/46,across),
                 g.math('ADD',g.math('MULTIPLY',.72,g.math('SINE',g.math('MULTIPLY',1/83,along))),
                        g.math('MULTIPLY',.24,g.math('SINE',g.math('MULTIPLY',1/23,along)))))
    crest=g.math('POWER',g.math('ADD',.5,g.math('MULTIPLY',.5,g.math('COSINE',phase))),3)
    wake_density=g.math('DIVIDE',g.math('ADD',.20,g.math('MULTIPLY',.80,crest)),.45)
    height=g.math('ADD',.40,g.math('MULTIPLY',.44,crest))
    scaled_z=g.math('DIVIDE',z,height)
    vertical=g.math('DIVIDE',g.math('EXPONENT',g.math('MULTIPLY',-.5,g.math('MULTIPLY',scaled_z,scaled_z))),
                    g.math('MULTIPLY',math.sqrt(math.tau),height))
    # Estimate each shell's geometric normal optical depth from its modelled
    # ice, using mean projected area for isotropically oriented fragments.
    cross=np.array([sum(f.area for f in obj.data.polygons)*.25 for obj in library.objects])
    edges=np.linspace(0,RESOLVED_OUTER_M,65)
    area,_=np.histogram(np.hypot(point[:,0],point[:,1]),edges,weights=cross[np.arange(len(radius))%len(cross)]*radius**2)
    occupied=area/(math.pi*np.diff(edges**2))
    lookup=bpy.data.images.new('Resolved ice · mean projected area per ring area',width=len(occupied),height=2,
                               alpha=False,float_buffer=True)
    lookup.colorspace_settings.name='Non-Color'
    pixels=np.ones((2,len(occupied),4),np.float32);pixels[:,:,:3]=occupied[None,:,None]
    lookup.pixels.foreach_set(pixels.ravel());lookup.update();lookup.pack()
    distance=g.vector('LENGTH',g.vector('MULTIPLY',co,(1,1,0)))
    coord=g.node('ShaderNodeCombineXYZ');g.put(coord.inputs['X'],g.math('MULTIPLY',distance,1/RESOLVED_OUTER_M))
    coord.inputs['Y'].default_value=.5
    projected=g.node('ShaderNodeTexImage','Column already represented by individual ice bodies')
    projected.image=lookup;projected.extension='EXTEND';g.put(projected.inputs['Vector'],coord.outputs[0])
    local=g.math('SUBTRACT',1,far_fraction(g,distance))
    small=g.math('MAXIMUM',0,g.math('SUBTRACT',g.math('MULTIPLY',local,tau),projected.outputs['Color']))
    finish_icy_volume(g,ice,g.math('MULTIPLY',small,g.math('MULTIPLY',wake_density,vertical)))
    width=2*RESOLVED_OUTER_M+4
    layer=stage.box('A-ring particle layer · 7 m thick',(0,0,0),(width,width,7),mat,0,cloud)
    layer['wake_spacing_m']=46
    layer['resolved_column_bins']=occupied.tolist()
    return layer


def fractured_ice(k):
    mat,g=material('Porous water ice · '+str(k+1))
    coord=g.node('ShaderNodeTexCoord').outputs['Generated']
    broad=g.noise(coord,5.2+k*0.3,5,0.69,0.56)
    crystalline=g.node('ShaderNodeTexVoronoi','Fracture seams')
    crystalline.feature='DISTANCE_TO_EDGE'
    g.put(crystalline.inputs['Vector'],coord)
    crystalline.inputs['Scale'].default_value=17+k
    impurity=g.math('ADD',g.math('MULTIPLY',broad,0.82),g.math('MULTIPLY',crystalline.outputs['Distance'],0.63))
    colour=g.ramp(impurity,[(0.21,(0.19,0.21,0.20)),(0.33,(0.40,0.42,0.39)),
                  (0.46,(0.55,0.64,0.68)),(0.61,(0.80,0.85,0.84)),(0.78,(0.91,0.93,0.91))])
    pits=g.noise(coord,58,4.5,0.68)
    bump=g.node('ShaderNodeBump')
    bump.inputs['Distance'].default_value=0.013
    bump.inputs['Strength'].default_value=0.48
    g.put(bump.inputs['Height'],g.math('ADD',g.math('MULTIPLY',pits,0.34),crystalline.outputs['Distance']))
    bs=g.node('ShaderNodeBsdfPrincipled')
    g.put(bs.inputs['Base Color'],colour)
    g.put(bs.inputs['Roughness'],g.ramp(broad,[(0.25,0.21),(0.60,0.59),(0.78,0.72)]))
    g.put(bs.inputs['Normal'],bump.outputs[0])
    bs.inputs['IOR'].default_value=1.31
    bs.inputs['Subsurface Weight'].default_value=0.14
    bs.inputs['Subsurface Scale'].default_value=0.032
    g.finish(bs.outputs[0])
    return mat


def fragment_collection():
    library=bpy.data.collections.new('Water ice · irregular fragment variants')
    ice=[fractured_ice(k) for k in range(5)]
    for k in range(8):
        bm=bmesh.new()
        bmesh.ops.create_icosphere(bm,subdivisions=4,radius=1)
        for v in bm.verts:
            xyz=v.co.copy()
            n=noise.fractal(xyz*2.4+Vector((9.7*k,0.2,3.1)),0.95,2.1,3)
            scarring=0.043*noise.noise_vector(xyz*18+Vector((k,0,4))).x
            v.co=Vector((xyz.x*(1.16+0.22*n+scarring),xyz.y*(0.80+0.30*n+scarring),xyz.z*(0.67+0.24*n)))
            # Fresh brittle fracture planes intersect the older pitted surfaces.
            v.co.z=min(v.co.z,0.46+0.17*v.co.x+0.09*v.co.y)
        mesh=bpy.data.meshes.new('Pitted ice rubble')
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth=True
        obj=bpy.data.objects.new('Aggregate '+str(k+1),mesh)
        mesh.materials.append(ice[k%len(ice)])
        library.objects.link(obj)
    return library


def populate(stage,anchor):
    rng=np.random.default_rng(199709)
    xyz,radius=resolved_field(rng)
    # A few coherent boulders and their faint wakes read in binocular depth.
    rocks=np.array([[-10,13,0.2],[3.8,8.1,0.35],[7.0,25,-0.4],[-3.7,-8,0.50]])
    xyz=np.vstack((xyz,rocks))
    radius=np.r_[radius,[1.42,1.18,1.92,0.88]]
    mesh=bpy.data.meshes.new('A-ring point distribution in metres')
    mesh.vertices.add(len(xyz))
    mesh.vertices.foreach_set('co',xyz.astype(np.float32).ravel())
    rad=mesh.attributes.new('ice_radius','FLOAT','POINT')
    rad.data.foreach_set('value',radius.astype(np.float32))
    rotation=mesh.attributes.new('ice_rotation','FLOAT_VECTOR','POINT')
    angles=rng.uniform(-math.pi,math.pi,(len(xyz),3))
    angles[:,1]=np.arcsin(rng.uniform(-1,1,len(xyz)))
    rotation.data.foreach_set('vector',angles.astype(np.float32).ravel())
    mesh.update()
    ob=stage.obj('Resolved ring particles',mesh,parent=anchor)
    ob['body_count']=len(xyz)
    group=bpy.data.node_groups.new('Physical ring grains','GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    nodes,links=group.nodes,group.links
    source=nodes.new('NodeGroupInput')
    dst=nodes.new('NodeGroupOutput')
    inst=nodes.new('GeometryNodeInstanceOnPoints')
    coll=nodes.new('GeometryNodeCollectionInfo')
    library=fragment_collection()
    coll.inputs['Collection'].default_value=library
    coll.inputs['Separate Children'].default_value=True
    coll.inputs['Reset Children'].default_value=True
    inst.inputs['Pick Instance'].default_value=True
    index=nodes.new('GeometryNodeInputIndex')
    for name,typ,input_name in [('ice_radius','FLOAT','Scale'),('ice_rotation','FLOAT_VECTOR','Rotation')]:
        attr=nodes.new('GeometryNodeInputNamedAttribute')
        attr.data_type=typ
        attr.inputs['Name'].default_value=name
        links.new(attr.outputs['Attribute'],inst.inputs[input_name])
    links.new(index.outputs[0],inst.inputs['Instance Index'])
    links.new(source.outputs['Geometry'],inst.inputs['Points'])
    links.new(coll.outputs['Instances'],inst.inputs['Instance'])
    links.new(inst.outputs['Instances'],dst.inputs['Geometry'])
    mod=ob.modifiers.new('Resolve each ice body','NODES')
    mod.node_group=group
    animate(ob,'location',[(108,(-1.8,0,0)),(126,(1.8,0.30,0))],linear=True)
    ob['resolved_extent_m']=RESOLVED_OUTER_M
    interparticle_medium(stage,ob,library,xyz,radius)
    return ob
