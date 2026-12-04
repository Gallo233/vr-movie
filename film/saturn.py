"""Sunlight, cloud bands and a hollow scattering atmosphere around Saturn."""
import math
import bmesh
import bpy
from mathutils import Vector

from geometry import RAD
from materials import material


def gas_surface():
    mat,g=material('Saturn · zonal ammonia clouds')
    local=g.node('ShaderNodeTexCoord').outputs['Object']
    measured=g.env('saturn.jpg',g.vector('NORMALIZE',local))
    bs=g.node('ShaderNodeBsdfDiffuse','Mapped cloud-top reflectance')
    g.put(bs.inputs['Color'],measured)
    g.finish(bs.outputs[0])
    return mat


def upper_atmosphere(stage,planet):
    physical_radius=60268000.0
    top=248000.0
    height=59500.0
    # The oblate cloud-top ellipsoid supplies the local coordinate system.
    # The two closed surfaces leave the whole interior free of volume steps.
    bm=bmesh.new()
    bmesh.ops.create_uvsphere(bm,u_segments=256,v_segments=128,radius=0.99982)
    bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bmesh.ops.create_uvsphere(bm,u_segments=256,v_segments=128,radius=1+top/physical_radius)
    mesh=bpy.data.meshes.new('Saturn stratosphere · closed ellipsoidal shell')
    bm.to_mesh(mesh);bm.free()
    mat,g=material('Saturn limb · molecular scattering and upper haze')
    mat.volume_intersection_method='ACCURATE'
    mat.cycles.volume_step_rate=0.045
    co=g.node('ShaderNodeTexCoord').outputs['Object']
    z=g.math('MAXIMUM',0,g.math('MULTIPLY',physical_radius,g.math('SUBTRACT',g.vector('LENGTH',co),1)))
    falloff=g.math('EXPONENT',g.math('DIVIDE',z,-height))
    scene_radius=planet.parent.scale.x*planet.scale.x
    inv_scale_height=physical_radius/(height*scene_radius)
    ray=g.node('ShaderNodeVolumeScatter','Hydrogen Rayleigh scattering')
    ray.phase='RAYLEIGH';ray.inputs['Color'].default_value=(0.18,0.41,1,1)
    g.put(ray.inputs['Density'],g.math('MULTIPLY',0.18*inv_scale_height,falloff))
    haze=g.node('ShaderNodeVolumeScatter','Upper photochemical haze')
    haze.inputs['Color'].default_value=(0.99,0.90,0.72,1)
    haze.inputs['Anisotropy'].default_value=0.57
    g.put(haze.inputs['Density'],g.math('MULTIPLY',0.043*inv_scale_height,falloff))
    medium=g.node('ShaderNodeAddShader')
    g.put(medium.inputs[0],ray.outputs[0]);g.put(medium.inputs[1],haze.outputs[0])
    g.finish(medium.outputs[0],volume=True)
    obj=stage.obj('Saturn · upper atmosphere',mesh,mat,parent=planet)
    obj['top_above_cloud_deck_m']=top
    return obj


def sunlight_direction(parent):
    # 72-degree solar phase, as in Cassini's natural-colour PIA06193 mosaic.
    # Choose the solution with the Sun on the left and above the ring plane.
    observer=(-parent.location).normalized()
    normal=parent.rotation_euler.to_matrix()@Vector((0,0,1))
    dot=observer.dot(normal)
    phase=math.cos(RAD(72));elevation=math.sin(RAD(16))
    component=(elevation-dot*phase)/(1-dot*dot)
    in_plane=observer*(phase-dot*component)+normal*component
    perpendicular=observer.cross(normal).normalized()*math.sqrt(max(0,1-in_plane.length_squared))
    sunward=min((in_plane+perpendicular,in_plane-perpendicular),key=lambda v:v.x)
    return -sunward
