"""Removable folded-steel access panels carried by the two main lift crowns."""
from functools import lru_cache
import math

import numpy as np

from geometry import TAU, mesh_data, orbit_xy
from materials import material


@lru_cache(maxsize=2)
def cover_mesh(open_splice=False):
    vertices=[];faces=[];exposure=[]
    # Each bay carries two separate, folded 49 mm covers with return flanges.
    # Intermediate face vertices confine paint damage to real panel edges.
    profile=[(14.63,.855),(14.665,1.025),(14.71,1.075),
             (14.76,1.075),(14.87,1.075),(15.42,1.075),(16.13,1.075),
             (16.25,1.075),(16.30,1.075),(16.36,1.017),(16.41,.67),
             (16.366,.657),(16.315,.988),(16.28,1.026),(14.735,1.026),(14.677,.846)]
    wear=[.75,.9,1,.42,.035,0,.02,.38,1,.86,.88,.57,.2,.18,.18,.64]
    half=TAU/64-.0028
    spans=[(-TAU/64-half,-TAU/64+half)]
    if open_splice:
        centre=TAU/64
        spans.extend(((centre-half,centre-.026),(centre+.026,centre+half)))
    else:
        spans.append((TAU/64-half,TAU/64+half))
    for left,right in spans:
        start=len(vertices)
        fractions=(-1,-.973,-.90,-.65,-.33,0,.33,.65,.90,.973,1)
        for j,t in enumerate(fractions):
            angle=(left+right)/2 + t*(right-left)/2
            end_wear=max(0,(abs(t)-.91)/.09)
            for (radius,z),radial_wear in zip(profile,wear):
                vertices.append(orbit_xy(radius,angle,z))
                exposure.append(max(radial_wear,end_wear))
            if j:
                previous=start+len(profile)*(j-1)
                for k in range(len(profile)):
                    n=(k+1)%len(profile)
                    faces.append((previous+k,previous+n,previous+len(profile)+n,previous+len(profile)+k))
        # The cross-section is a concave folded strip. Blender tessellates
        # the planar end faces without covering the space below the panel.
        faces.append(tuple(start+k for k in reversed(range(len(profile)))))
        last=start+len(profile)*(len(fractions)-1)
        faces.append(tuple(last+k for k in range(len(profile))))
    result=mesh_data('Two folded, edge-returned crown covers',vertices,faces)
    field=result.attributes.new('Paint edge exposure','FLOAT','POINT')
    field.data.foreach_set('value',np.asarray(exposure,np.float32))
    if result.validate():raise ValueError('Invalid folded cover')
    return result


@lru_cache(maxsize=1)
def cover_material():
    mat,g=material('Guide panel · chipped off-white enamel on folded steel')
    local=g.node('ShaderNodeTexCoord').outputs['Object']
    random=g.node('ShaderNodeObjectInfo').outputs['Random']
    pos=g.vector('ADD',local,g.vector('SCALE',(4.19,-2.93,1.02),random))
    edge=g.node('ShaderNodeAttribute');edge.attribute_name='Paint edge exposure'
    grain=g.noise(pos,42,3.4,.63,.12)
    dirt=g.noise(pos,1.19,4.4,.62,.25)
    chips=g.ramp(g.math('MULTIPLY',edge.outputs['Fac'],grain),[(.32,0),(.59,.91),(.76,1)])
    tint=g.vector('SCALE',(.82,.825,.79),g.math('ADD',.82,g.math('MULTIPLY',dirt,.21)))
    metal=g.tile('rusty_painted_metal-Diffuse.jpg',g.vector('SCALE',pos,.71))
    mix=g.node('ShaderNodeMixRGB');g.put(mix.inputs[0],chips);g.put(mix.inputs[1],tint)
    g.put(mix.inputs[2],g.vector('ADD',(.07,.076,.084),g.vector('SCALE',metal,.32)))
    bs=g.node('ShaderNodeBsdfPrincipled');g.put(bs.inputs['Base Color'],mix.outputs[0])
    rough=g.tile('metal_plate_02-Rough.jpg',g.vector('SCALE',pos,1.17),True)
    g.put(bs.inputs['Metallic'],g.math('ADD',.035,g.math('MULTIPLY',chips,.74)))
    g.put(bs.inputs['Roughness'],g.math('ADD',.32,g.math('MULTIPLY',rough,.26)))
    bs.inputs['Coat Weight'].default_value=.24;bs.inputs['Coat Roughness'].default_value=.25
    bump=g.node('ShaderNodeBump');bump.inputs['Distance'].default_value=.0006
    g.put(bump.inputs['Height'],grain);g.put(bs.inputs['Normal'],bump.outputs[0]);g.finish(bs.outputs[0])
    return mat


def mount_deck_covers(stage,frame,dark,alloy):
    mat=cover_material()
    for bay in range(16):
        angle=TAU*bay/16
        open_splice=bay in (1,3,6,10,13,15)
        stage.obj('Crown deck skin',cover_mesh(open_splice),mat,parent=frame,rot=(0,0,angle))
        for sign in (-1,1):
            az=angle+sign*.169
            for radial in (14.89,16.11):
                stage.tube('Deck stud',orbit_xy(radial,az,1.085),.072,.058,alloy,frame,seg=6)
        if open_splice:
            # Access to the expansion link stays open at each splice. A cross
            # pin joins the raised forks above the lower load-bearing beam.
            a=angle+TAU/64
            stage.box('Accessible expansion link',orbit_xy(15.54,a,.94),(1.56,.31,.36),dark,.025,frame,(0,0,a))
            for radius in (15.06,15.94):
                stage.box('Expansion bearing cheek',orbit_xy(radius,a,1.10),(.15,.57,.49),mat,.046,frame,(0,0,a))
            stage.bar('Pinned expansion knuckle',orbit_xy(14.91,a,1.22),orbit_xy(16.11,a,1.22),.126,alloy,frame,seg=24)
    for i in range(32):
        a=TAU*(i+.5)/32
        stage.box('Folded cover cross bearer',orbit_xy(15.50,a,.854),(1.88,.17,.350),dark,.018,frame,(0,0,a))
        stage.box('Cover bearer lower flange',orbit_xy(15.48,a,.698),(1.9,.35,.061),alloy,.011,frame,(0,0,a))
        stage.bar('Outboard bracket diagonal',orbit_xy(15.06,a,-.43),orbit_xy(16.12,a,.737),.083,alloy,frame,seg=12)
    frame['cover_clear_inner_radius_m']=14.63
    frame['cover_return_outer_radius_m']=16.41
    frame['cover_stud_engagement_m']=1.075-(1.085-.058/2)
    frame['accessible_cover_splices']=6
