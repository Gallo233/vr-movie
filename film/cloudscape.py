"""True 3D water-cloud extinction and altitude-dependent aerial perspective."""
import math
import random
from functools import lru_cache

import bpy
from mathutils import Vector
from geometry import animate
from materials import ASSETS,material


def cloud_grid(level):
    kind='WDAS cumulus'
    volume=bpy.data.volumes.new(kind+' · '+level)
    volume.filepath=str(ASSETS/f'cloud-{level}.vdb')
    volume.display.density=0.28
    mat,g=material(kind+' water droplets · '+level)
    scatter=g.node('ShaderNodeVolumePrincipled')
    scatter.inputs['Color'].default_value=(0.999,0.9995,1,1)
    scatter.inputs['Anisotropy'].default_value=0.64
    scatter.inputs['Density Attribute'].default_value=''
    density=g.node('ShaderNodeVolumeInfo','WDAS water-droplet density').outputs['Density']
    local=g.node('ShaderNodeTexCoord').outputs['Object']
    seed=g.node('ShaderNodeObjectInfo').outputs['Random']
    local=g.vector('ADD',local,g.vector('SCALE',(27.3,8.9,17.6),seed))
    eddies=g.noise(local,0.068,4.2,0.63,0.37)
    wisps=g.noise(local,0.21,3.8,0.62,0.31)
    humidity=g.math('ADD',g.math('MULTIPLY',eddies,0.69),g.math('MULTIPLY',wisps,0.31))
    # Erode the outskirts and vary the optical depth of the interior. The
    # local coordinates travel with the animated volume as the wind advects it.
    erosion=g.math('MULTIPLY',0.24,g.math('MAXIMUM',0,g.math('SUBTRACT',0.57,humidity)))
    droplets=g.math('MAXIMUM',0,g.math('SUBTRACT',density,erosion))
    turbulence=g.ramp(humidity,[(0.24,0.23),(0.44,0.65),(0.58,1.0),(0.76,1.0)])
    coefficient=0.38 if level=='half' else 0.29
    g.put(scatter.inputs['Density'],g.math('MULTIPLY',coefficient,g.math('MULTIPLY',droplets,turbulence)))
    g.finish(scatter.outputs[0],volume=True)
    volume.materials.append(mat)
    return volume


def bank(stage,grid,centre,dimensions,yaw,wind):
    obj=stage.obj('Cumulus · '+grid.name,grid)
    # The Disney source is Y-up. Reorient its density grid to Blender Z-up
    # before placing its physical centre in the valley.
    obj.scale=(dimensions[0]/413.088,dimensions[2]/280.8,dimensions[1]/509.184)
    obj.rotation_euler=(math.pi/2,0,yaw)
    source=Vector((-9.984,73.008,-42.64))
    local=Vector([source[i]*obj.scale[i] for i in range(3)])
    start=Vector(centre)-obj.rotation_euler.to_matrix()@local
    animate(obj,'location',[(72,start),(90,start+Vector(wind))],linear=True)
    return obj


def sheared_clouds(stage):
    mat,g=material('Wind shear · partially condensed water vapour')
    mat.volume_intersection_method='ACCURATE'
    local=g.node('ShaderNodeTexCoord').outputs['Generated']
    radial=g.vector('LENGTH',g.vector('SCALE',g.vector('SUBTRACT',local,(0.5,0.5,0.5)),2))
    envelope=g.ramp(radial,[(0.18,1),(0.56,0.78),(0.83,0.24),(1,0)])
    offset=g.vector('SCALE',(7.7,5.1,2.3),g.node('ShaderNodeObjectInfo').outputs['Random'])
    folded=g.vector('ADD',g.vector('MULTIPLY',local,(6.2,13.7,3.8)),offset)
    eddies=g.noise(folded,1,5.1,0.58,0.72)
    filaments=g.noise(folded,4.4,3.6,0.63,0.39)
    humidity=g.math('ADD',g.math('MULTIPLY',eddies,0.76),g.math('MULTIPLY',filaments,0.24))
    liquid=g.ramp(humidity,[(0.42,0),(0.50,0.08),(0.61,0.54),(0.74,0.96)])
    water=g.node('ShaderNodeVolumeScatter','Wind-torn condensation')
    water.inputs['Color'].default_value=(0.995,0.997,1,1)
    water.inputs['Anisotropy'].default_value=0.72
    g.put(water.inputs['Density'],g.math('MULTIPLY',0.0031,g.math('MULTIPLY',envelope,liquid)))
    g.finish(water.outputs[0],volume=True)
    # Long axes follow the valley wind. The bounding box is empty outside
    # the ellipsoidal falloff, including its corners and all six faces.
    patches=[
        ((-2570,2130,-2050),(5810,2310,690),0.33),((4910,2900,-2330),(5200,2570,710),0.21),
        ((-1190,-1710,-2880),(5070,2160,510),0.42),((-550,6230,-2600),(6310,2870,730),0.30),
        ((3410,7220,-2900),(6200,2610,580),0.28),((-5430,3400,-2170),(6140,2380,610),0.41),
        ((3100,15200,-2970),(13000,4800,640),0.37),((-12600,23900,-2060),(18000,5800,750),0.33),
        ((14300,31500,-1880),(21000,7900,890),0.28)]
    for pos,size,yaw in patches:
        veil=stage.box('Sheared cloud filament',pos,size,mat,0,rot=(0,0,yaw))
        animate(veil,'location',[(72,pos),(90,Vector(pos)+Vector((151,64,7)))],linear=True)


@lru_cache(maxsize=2)
def stack_vapour(apron=False):
    mat,g=material('Ground relief · wet outlet steam' if apron else 'Steam · condensation, rise and downwind dilution')
    mat.volume_intersection_method='ACCURATE'
    q=g.node('ShaderNodeTexCoord').outputs['Generated']
    xyz=g.node('ShaderNodeSeparateXYZ');g.put(xyz.inputs[0],q)
    x,y,z=xyz.outputs['X'],xyz.outputs['Y'],xyz.outputs['Z']
    clock=g.node('ShaderNodeValue','Advection along the outlet').outputs[0]
    animate(clock,'default_value',[(72,0),(90,6.8)],linear=True)
    advect=g.node('ShaderNodeCombineXYZ');g.put(advect.inputs['X'],clock)
    seed=g.node('ShaderNodeObjectInfo').outputs['Random']
    flow=g.vector('SUBTRACT',g.vector('MULTIPLY',q,(9.3,5.5,4.7)),advect.outputs[0])
    flow=g.vector('ADD',flow,g.vector('SCALE',(4.7,2.5,8.6),seed))
    coarse=g.noise(flow,0.71,4.3,0.62,0.51)
    fine=g.noise(flow,2.91,3.8,0.62,0.39)
    rise=g.math('MULTIPLY',0.49,g.math('SUBTRACT',1,g.math('EXPONENT',g.math('MULTIPLY',-6.6,x))))
    centre=g.math('ADD',0.10,g.math('ADD',rise,g.math('MULTIPLY',x,g.math('SUBTRACT',coarse,0.50))))
    cross=g.node('ShaderNodeCombineXYZ')
    centre_y=0.5
    if apron:
        # A directed discharge billows sideways as it entrains cold ambient air.
        centre_y=g.math('ADD',0.5,g.math('MULTIPLY',x,g.math('MULTIPLY',0.65,g.math('SUBTRACT',coarse,0.5))))
    g.put(cross.inputs['Y'],g.math('MULTIPLY',4.3 if apron else 5.2,g.math('SUBTRACT',y,centre_y)))
    g.put(cross.inputs['Z'],g.math('MULTIPLY',3.7,g.math('SUBTRACT',z,centre)))
    width=g.math('ADD',0.15,g.math('MULTIPLY',x,g.math('ADD',0.79,coarse)))
    normalized=g.math('DIVIDE',g.vector('LENGTH',cross.outputs[0]),width)
    edge=g.ramp(normalized,[(0,1),(0.29,0.91),(0.66,0.40),(0.96,0)])
    liquid=g.ramp(g.math('ADD',g.math('MULTIPLY',coarse,0.67),g.math('MULTIPLY',fine,0.33)),
                  [(0.34,0.04),(0.49,0.39),(0.65,1)])
    life=g.ramp(x,[(0,0),(0.044,0.60),(0.12,1),(0.47,0.67),(0.85,0.19),(1,0)])
    vapor=g.node('ShaderNodeVolumeScatter','Condensed droplets')
    vapor.inputs['Color'].default_value=(0.995,0.997,1,1);vapor.inputs['Anisotropy'].default_value=0.49
    g.put(vapor.inputs['Density'],g.math('MULTIPLY',0.046 if apron else 0.018,
          g.math('MULTIPLY',life,g.math('MULTIPLY',edge,liquid))))
    g.finish(vapor.outputs[0],volume=True)
    return mat


def valley_cloud_water(stage):
    volume=bpy.data.volumes.new('Valley cloud water · three registered LES times')
    volume.filepath=str(ASSETS/'valley-cloud-water.vdb')
    mat,g=material('Shallow convection · evolving water droplet extinction')
    data=[]
    for name in ('density','density_10s','density_20s'):
        field=g.node('ShaderNodeAttribute',name)
        field.attribute_type='GEOMETRY';field.attribute_name=name
        data.append(field.outputs['Fac'])
    weights=[]
    for first in (72,82):
        weight=g.node('ShaderNodeValue',f'Simulation time from {first} seconds').outputs[0]
        animate(weight,'default_value',[(first,0.0),(first+10,1.0)],linear=True)
        weights.append(weight)
    extinction=data[0]
    for k,weight in enumerate(weights):
        change=g.math('MULTIPLY',weight,g.math('SUBTRACT',data[k+1],data[k]))
        extinction=g.math('ADD',extinction,change)
    water=g.node('ShaderNodeVolumeScatter','Liquid water, 10 micron effective radius')
    water.inputs['Color'].default_value=(.9995,.9997,.9998,1)
    water.phase='MIE'
    water.inputs['Diameter'].default_value=20.0
    g.put(water.inputs['Density'],g.math('MAXIMUM',0,extinction))
    g.finish(water.outputs[0],volume=True);volume.materials.append(mat)
    obj=stage.obj('Valley cloud field · UCLA-LES',volume,pos=(-1640,1300,-4300),rot=(0,0,.31))
    obj['cloud_field_source']='Jakub and Gregor 2022, doi:10.57970/5d0k9-q2n86'
    obj['simulation_times_s']=[14400,14410,14420]
    return obj


def populate(stage):
    valley_cloud_water(stage)
    grids={level:cloud_grid(level) for level in ('quarter','half')}
    banks=[
        ('half',(4850,2370,-2187.96),(3139.4688,3869.7984,2134.08),-2.66),
        ('quarter',(-680,-2950,-3220),(3280,3710,890),0.4),
        ('quarter',(-750,7230,-2850),(4380,3920,1060),2.2),
        ('quarter',(4710,7330,-2850),(4960,5730,2020),-0.72),
        ('quarter',(-5700,3210,-2010),(4210,5920,2180),1.36),
        ('quarter',(2980,5050,-4050),(1460,1990,610),2.9),
        ]
    rng=random.Random(11672)
    for k in range(26):
        x=rng.uniform(-31000,31000)
        y=rng.uniform(9600,39000) if k%3 else rng.uniform(-17000,11500)
        if -5600<x<6700 and y<9200:
            continue
        banks.append(('quarter',(x,y,rng.uniform(-3400,-1800)),
                      (rng.uniform(3200,7900),rng.uniform(3600,7600),rng.uniform(900,2510)),
                      rng.uniform(-math.pi,math.pi)))
    # A second weather front crosses the distant ridgelines, following the
    # curvature of the terrain instead of ending at the local survey edge.
    earth_radius=6378137.0
    for k in range(34):
        az=-math.pi+2*math.pi*k/34+rng.uniform(-0.08,0.08)
        distance=rng.uniform(42000,155000)
        x,y=distance*math.cos(az),distance*math.sin(az)
        sag=2*earth_radius*math.sin(distance/(2*earth_radius))**2
        z=rng.uniform(-3200,-1400)-sag
        banks.append(('quarter',(x,y,z),(rng.uniform(6100,15400),rng.uniform(5500,11900),
                                           rng.uniform(1250,3260)),az+rng.uniform(-1,1)))
    for level,centre,dimensions,yaw in banks:
        bank(stage,grids[level],centre,dimensions,yaw,(90,29,4.0))
    from terrain import SITE
    for az,distance,z,length in ((0.20,1550,470,670),(1.93,1780,375,860),
                                 (2.84,1540,450,590),(3.57,1680,425,770),
                                 (4.92,1760,390,650),(5.70,1750,350,810)):
        source=Vector(SITE)+Vector((math.cos(az)*distance,math.sin(az)*distance,z))
        bank(stage,grids['quarter'],source,(length,length*0.58,250),az+0.25,(175,74,42))
    sheared_clouds(stage)
    mat,g=material('Troposphere · molecular haze in world metres')
    pos=g.node('ShaderNodeNewGeometry').outputs['Position']
    xyz=g.node('ShaderNodeSeparateXYZ')
    g.put(xyz.inputs[0],pos)
    ground=(SITE[0],SITE[1],0)
    horizontal=g.vector('MULTIPLY',g.vector('SUBTRACT',pos,ground),(1,1,0))
    curvature=g.math('MULTIPLY',g.vector('DOT_PRODUCT',horizontal,horizontal),1/(2*earth_radius))
    dz=g.math('MAXIMUM',0,g.math('ADD',g.math('ADD',xyz.outputs['Z'],4800),curvature))
    falloff=g.math('EXPONENT',g.math('MULTIPLY',dz,-1/3300))
    extinction=g.math('MULTIPLY',0.000048,falloff)
    haze=g.node('ShaderNodeVolumeScatter')
    haze.inputs['Color'].default_value=(0.64,0.78,0.95,1)
    haze.inputs['Anisotropy'].default_value=0.47
    g.put(haze.inputs['Density'],extinction)
    g.finish(haze.outputs[0],volume=True)
    stage.box('Atmospheric volume · curved regional troposphere',(SITE[0],SITE[1],-10500),
              (920000,920000,55000),mat,bevel=0)
