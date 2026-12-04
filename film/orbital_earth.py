"""Measured global topography, a radial atmosphere and 3D weather from orbital altitude."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from terrain import tile_elevation


ROOT=Path(__file__).resolve().parent
EARTH_RADIUS=6371000.0
RELIEF=ROOT/'assets/earth-relief.npz'


def prepare():
    # Keep a high-resolution Mercator lattice. Cycles' environment map uses
    # negative azimuth for increasing terrestrial longitude.
    z=3
    side=2**z
    grid=np.empty((side*256,side*256),dtype=np.int16)
    with ThreadPoolExecutor(max_workers=5) as pool:
        for (_,x,y),height in pool.map(tile_elevation,[(z,x,y) for x in range(side) for y in range(side)]):
            grid[y*256:(y+1)*256,x*256:(x+1)*256]=np.rint(height).astype(np.int16)
    if grid.min()>-1000 or grid.max()<6000:
        raise ValueError('Incomplete global topography')
    np.savez_compressed(RELIEF,elevation=grid)
    print('Global elevation in metres',grid.shape,grid.min(),grid.max(),flush=True)


@lru_cache(maxsize=1)
def surface_mesh():
    from geometry import sphere_data
    grid=np.load(RELIEF)['elevation']
    mesh=sphere_data(900,450).copy()
    mesh.name='Global relief · coasts at sea level'
    xyz=np.empty(3*len(mesh.vertices),dtype=np.float32)
    mesh.vertices.foreach_get('co',xyz)
    xyz=xyz.reshape(-1,3)
    xyz/=np.linalg.norm(xyz,axis=1)[:,None]
    phi=np.arcsin(np.clip(xyz[:,2],-1,1))
    u=0.5-np.arctan2(xyz[:,1],xyz[:,0])/(2*np.pi)
    valid=abs(phi)<=np.radians(85.05113)
    # The dataset ends at the Web Mercator limits. Continue the polar ice
    # cap at the last measured latitude, tapering to its average at the pole.
    v=(1-np.arcsinh(np.tan(np.clip(phi,-1.4844222,1.4844222)))/np.pi)/2
    h,w=grid.shape
    px=u*w-0.5
    py=np.clip(v*h-0.5,0,h-1)
    x0=np.floor(px).astype(int)
    y0=np.floor(py).astype(int)
    dx,dy=px-x0,py-y0
    y1=np.minimum(y0+1,h-1)
    low=grid[y0,x0%w]*(1-dx)+grid[y0,(x0+1)%w]*dx
    high=grid[y1,x0%w]*(1-dx)+grid[y1,(x0+1)%w]*dx
    elevation=low*(1-dy)+high*dy
    if np.any(~valid):
        t=np.clip((abs(np.degrees(phi[~valid]))-85.05113)/(90-85.05113),0,1)
        cap=np.where(phi[~valid]>0,grid[0].mean(),grid[-1].mean())
        elevation[~valid]=elevation[~valid]*(1-t)+cap*t
    elevation=np.maximum(elevation,0).astype(np.float32)
    mesh.vertices.foreach_set('co',(xyz*(1+elevation[:,None]/EARTH_RADIUS)).astype(np.float32).ravel())
    height=mesh.attributes.new('land elevation in metres','FLOAT','POINT')
    height.data.foreach_set('value',elevation)
    mesh.update()
    return mesh


@lru_cache(maxsize=1)
def shell_mesh():
    import bmesh
    import bpy
    bm=bmesh.new()
    # Inward-facing lower surface leaves a genuinely hollow volume.
    bmesh.ops.create_uvsphere(bm,u_segments=320,v_segments=160,radius=0.9998)
    bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    bmesh.ops.create_uvsphere(bm,u_segments=320,v_segments=160,radius=1+76000/EARTH_RADIUS)
    mesh=bpy.data.meshes.new('Closed atmosphere · surface to 76 km')
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def atmosphere_volume(radius):
    from materials import material
    mat,g=material('Orbital weather column · '+str(round(radius)))
    mat.volume_intersection_method='ACCURATE'
    mat.cycles.volume_step_rate=0.032
    coord=g.node('ShaderNodeTexCoord').outputs['Object']
    direction=g.vector('NORMALIZE',coord)
    # Density is a function of a 3D point inside the shell, in physical
    # metres above the planet. A cloud map only locates the weather systems.
    z=g.math('MAXIMUM',0,g.math('MULTIPLY',EARTH_RADIUS,g.math('SUBTRACT',g.vector('LENGTH',coord),1)))
    ratio=EARTH_RADIUS/radius
    air=g.node('ShaderNodeVolumeScatter','Rayleigh scattering with 8 km scale height')
    if 'phase' in air.bl_rna.properties:
        air.phase='RAYLEIGH'
    air.inputs['Color'].default_value=(0.175,0.407,1,1)
    g.put(air.inputs['Density'],g.math('MULTIPLY',0.000032*ratio,g.math('EXPONENT',g.math('MULTIPLY',z,-1/8000))))
    coverage=g.env('8k_earth_clouds.jpg',direction,raw=True)
    weather=g.ramp(coverage,[(0.04,0),(0.23,0.14),(0.44,0.50),(0.79,0.94),(0.99,1)])
    rough=g.noise(coord,640,4,0.58,0.53)
    cells=g.noise(coord,2300,3.5,0.63,0.18)
    base=g.math('ADD',900,g.math('MULTIPLY',rough,1350))
    top=g.math('ADD',base,g.math('ADD',950,g.math('MULTIPLY',weather,g.math('ADD',2100,g.math('MULTIPLY',rough,6400)))))
    above=g.ramp(g.math('MULTIPLY',g.math('SUBTRACT',z,base),1/470),[(0,0),(0.90,1)])
    below=g.ramp(g.math('MULTIPLY',g.math('SUBTRACT',top,z),1/1750),[(0,0),(0.93,1)])
    envelope=g.math('MULTIPLY',above,below)
    lumps=g.ramp(g.math('ADD',g.math('MULTIPLY',weather,0.69),g.math('MULTIPLY',cells,0.42)),
                 [(0.21,0),(0.36,0.09),(0.53,0.42),(0.78,1)])
    droplets=g.node('ShaderNodeVolumeScatter','Water droplets in the finite cloud column')
    droplets.inputs['Color'].default_value=(0.995,0.997,1,1)
    droplets.inputs['Anisotropy'].default_value=0.64
    g.put(droplets.inputs['Density'],g.math('MULTIPLY',0.00105*ratio,g.math('MULTIPLY',lumps,envelope)))
    scattering=g.node('ShaderNodeAddShader')
    g.put(scattering.inputs[0],air.outputs[0])
    g.put(scattering.inputs[1],droplets.outputs[0])
    g.finish(scattering.outputs[0],volume=True)
    return mat


def ocean(stage,pos,radius,angles):
    from materials import ocean_surface
    land=stage.obj('Ocean world · measured relief',surface_mesh(),ocean_surface(),pos,rot=angles)
    land.scale=(radius,)*3
    weather=stage.obj('Orbital atmosphere · physical cloud depth',shell_mesh(),atmosphere_volume(radius),parent=land)
    weather['top_of_atmosphere_m']=76000
    land['earth_radius_m']=EARTH_RADIUS
    return land


if __name__=='__main__':
    prepare()
