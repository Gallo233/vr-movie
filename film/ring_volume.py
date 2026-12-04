"""Finite A/B/C/F ring layer with radius-dependent extinction and bending waves."""
import math
from pathlib import Path
import numpy as np
import bpy

from materials import ASSETS,material


INNER=74000*44.7/60268
OUTER=140750*44.7/60268
THICKNESS=7.0
RESOLVED_OUTER_M=1800.0
OCCULTATION=Path(__file__).parent/'measurements/voyager2-saturn-5km.tab'


def optical_depth_image():
    """Normal optical depth from the five-kilometre Voyager 2 UVS occultation."""
    prior=bpy.data.images.get('Voyager 2 UVS · normal optical depth')
    if prior:return prior
    samples=np.loadtxt(OCCULTATION,delimiter=',')
    radius,signal,depth=samples[:,0],samples[:,1],samples[:,3]
    if len(radius)!=12846 or not np.all(np.diff(radius)==5) or radius[0]!=73665:
        raise ValueError('Expected the calibrated Voyager 2 delta Sco egress profile')
    # The PDS label marks two missing samples with zero signal and fully
    # opaque samples with 99. At tau=6 less than 0.25% of normal light passes.
    valid=signal>0
    observed=np.interp(radius,radius[valid],np.clip(depth[valid],0,6))
    observed=np.convolve(observed,[0.20,0.60,0.20],mode='same')
    bins=12288
    r=74000+(np.arange(bins)+0.5)*(140750-74000)/bins
    tau=np.interp(r,radius,observed,right=0)
    # The observed egress stops at 137,890 km. Its extension to the thin
    # F-ring core is a model constrained by the Cassini colour mosaic.
    outside=r>radius[-1]
    tau[outside]=0.003+0.34*np.exp(-((r[outside]-140220)/24)**2)
    pixels=np.ones((2,bins,4),np.float32)
    pixels[:,:,:3]=tau[None,:,None]/6
    image=bpy.data.images.new('Voyager 2 UVS · normal optical depth',width=bins,height=2,alpha=False,float_buffer=True)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(pixels.ravel());image.update();image.pack()
    return image


def layer_mesh(physical_scale):
    # A continuous annulus with opposite faces and closed boundaries, in
    # planet coordinates. Disconnected local grains use the same metre scale.
    azimuths,radial=768,176
    a=np.arange(azimuths,dtype=np.float64)[:,None]*(2*math.pi/azimuths)
    u=np.linspace(0,1,radial+1)[None,:]
    radius=INNER+(OUTER-INNER)*u
    x=np.cos(a)*radius
    y=np.sin(a)*radius
    # Low-amplitude bending waves, growing at the outer edge. Both sides
    # have the same displaced midplane and a positive physical separation.
    mid=(0.31*np.sin(7*a+u*26)+u**5*1.23*np.sin(3*a-23*u))/physical_scale
    upper=np.stack((x,y,mid+THICKNESS/(2*physical_scale)),axis=-1).reshape(-1,3)
    lower=np.stack((x,y,mid-THICKNESS/(2*physical_scale)),axis=-1).reshape(-1,3)
    verts=np.vstack((upper,lower)).astype(np.float32)
    base=np.arange(azimuths*(radial+1),dtype=np.int32).reshape(azimuths,radial+1)
    following=np.roll(base,-1,axis=0)
    top=np.stack((base[:,:-1],base[:,1:],following[:,1:],following[:,:-1]),axis=-1).reshape(-1,4)
    offset=len(upper)
    sides=[np.column_stack((base[:,k],following[:,k],following[:,k]+offset,base[:,k]+offset))
           for k in (0,radial)]
    faces=np.vstack((top,top[:,::-1]+offset,sides[0],sides[1][:,::-1])).astype(np.int32)
    mesh=bpy.data.meshes.new('Closed seven-metre ring · upper/lower surfaces and edges')
    mesh.vertices.add(len(verts));mesh.vertices.foreach_set('co',verts.ravel())
    mesh.loops.add(faces.size);mesh.loops.foreach_set('vertex_index',faces.ravel())
    mesh.polygons.add(len(faces));mesh.polygons.foreach_set('loop_start',np.arange(0,faces.size,4,dtype=np.int32))
    mesh.update(calc_edges=True)
    return mesh


def observed_optics(g,parent):
    coords=g.node('ShaderNodeTexCoord','Saturn equatorial coordinates')
    coords.object=parent
    xy=g.vector('MULTIPLY',coords.outputs['Object'],(1,1,0))
    radius=g.math('DIVIDE',g.math('SUBTRACT',g.vector('LENGTH',xy),INNER),OUTER-INNER)
    uv=g.node('ShaderNodeCombineXYZ')
    g.put(uv.inputs['X'],radius);uv.inputs['Y'].default_value=0.5
    profile=g.node('ShaderNodeTexImage','Cassini radial ice reflectance')
    profile.image=bpy.data.images.load(str(ASSETS/'cassini-ring-profile.png'),check_existing=True)
    profile.image.alpha_mode='STRAIGHT';profile.extension='EXTEND'
    g.put(profile.inputs['Vector'],uv.outputs[0])
    occultation=g.node('ShaderNodeTexImage','Voyager 2 delta Sco normal optical depth · 5 km samples')
    occultation.image=optical_depth_image();occultation.extension='EXTEND'
    g.put(occultation.inputs['Vector'],uv.outputs[0])
    tau=g.math('MULTIPLY',6,occultation.outputs['Color'])
    gray=g.node('ShaderNodeRGBToBW');g.put(gray.inputs[0],profile.outputs['Color'])
    inclusions=g.vector('ADD',g.vector('SCALE',profile.outputs['Color'],0.75),
                       g.vector('SCALE',(0.23,0.23,0.23),gray.outputs[0]))
    ice=g.vector('MINIMUM',(0.96,0.96,0.96),g.vector('ADD',(0.26,0.27,0.28),inclusions))
    return coords.outputs['Object'],xy,radius,tau,ice


def far_fraction(g,distance):
    return g.ramp(g.math('MULTIPLY',distance,1/RESOLVED_OUTER_M),[(0,0),(.75,0),(1,1)],'Handoff to global ring')


def finish_icy_volume(g,ice,extinction):
    # Scattering and absorption together supply the measured extinction.
    scatter=g.node('ShaderNodeVolumeScatter')
    g.put(scatter.inputs['Color'],ice)
    scatter.inputs['Anisotropy'].default_value=-0.12
    g.put(scatter.inputs['Density'],extinction)
    absorption=g.node('ShaderNodeVolumeAbsorption')
    g.put(absorption.inputs['Color'],ice)
    g.put(absorption.inputs['Density'],extinction)
    medium=g.node('ShaderNodeAddShader')
    g.put(medium.inputs[0],scatter.outputs[0]);g.put(medium.inputs[1],absorption.outputs[0])
    g.finish(medium.outputs[0],volume=True)


def populate(stage,parent,anchor):
    mat,g=material('Cassini ring volume · radius-dependent ice extinction')
    mat.volume_intersection_method='ACCURATE'
    mat.cycles.volume_step_rate=0.04
    co,xy,u,tau,ice=observed_optics(g,parent)
    axis=g.node('ShaderNodeSeparateXYZ')
    g.put(axis.inputs[0],co)
    theta=g.math('ARCTAN2',axis.outputs['Y'],axis.outputs['X'])
    a=g.math('ADD',g.math('MULTIPLY',7,theta),g.math('MULTIPLY',26,u))
    b=g.math('SUBTRACT',g.math('MULTIPLY',3,theta),g.math('MULTIPLY',23,u))
    mid=g.math('ADD',g.math('MULTIPLY',.31,g.math('SINE',a)),
               g.math('MULTIPLY',1.23,g.math('MULTIPLY',g.math('POWER',u,5),g.math('SINE',b))))
    z=g.math('SUBTRACT',g.math('MULTIPLY',parent.scale.x,axis.outputs['Z']),mid)
    z_over_h=g.math('MULTIPLY',z,2/THICKNESS)
    dome=g.math('MAXIMUM',0,g.math('SUBTRACT',1,g.math('MULTIPLY',z_over_h,z_over_h)))
    # The integral of (15/8)(1-s²)² over s in [-1,1], divided by two, is one.
    vertical=g.math('MULTIPLY',15/(8*THICKNESS),g.math('MULTIPLY',dome,dome))
    patch=g.node('ShaderNodeTexCoord','Resolved particle patch')
    patch.object=anchor
    distance=g.vector('LENGTH',g.vector('MULTIPLY',patch.outputs['Object'],(1,1,0)))
    lanes=g.noise(g.vector('MULTIPLY',xy,(23.0,6.0,1)),1,3.6,0.63,0.65)
    coherence=g.ramp(lanes,[(0.17,0.82),(0.50,1.0),(0.81,1.15)])
    extinction=g.math('MULTIPLY',g.math('MULTIPLY',tau,vertical),g.math('MULTIPLY',far_fraction(g,distance),coherence))
    finish_icy_volume(g,ice,extinction)
    obj=stage.obj('Cassini rings · finite volume',layer_mesh(parent.scale.x),mat,parent=parent)
    obj['physical_layer_thickness_m']=THICKNESS
    return obj
