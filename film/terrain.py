"""Prepare and build the actual Argentière / Mont Blanc relief in metres."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from urllib.request import Request, urlopen
import math

import numpy as np

ROOT=Path(__file__).resolve().parent
LONGITUDE,LATITUDE=6.922,45.981
RADIUS=6378137.0
SITE=np.array((2730.0,3620.0,-4640.0))
FAR_RANGE=430000.0


def prepared_ground(x,y,measured,centre):
    radius=((abs(x)/1.08)**4+abs(y)**4)**0.25
    u=np.clip((radius-2400)/2200,0,1)
    blend=u*u*(3-2*u)
    sag=2*RADIUS*np.sin(np.hypot(x,y)/(2*RADIUS))**2
    return SITE[2]-6+(measured-centre)*blend+(1-blend)*(4.5*np.sin(x/860)+3.3*np.sin(y/1090))-sag*blend


@lru_cache(maxsize=1)
def local_surface():
    with np.load(ROOT/'assets/argentiere-relief.npz') as data:
        axis=data['axis'];h=data['height']
    x,y=np.meshgrid(axis,axis);n=len(axis)
    return axis,h,prepared_ground(x,y,h,h[n//2,n//2])


def ground_height(x,y):
    """Exact triangle elevation at an installation's world-space XY position."""
    axis,_,z=local_surface()
    x,y=x-SITE[0],y-SITE[1]
    i=int(np.clip(np.searchsorted(axis,x)-1,0,len(axis)-2))
    j=int(np.clip(np.searchsorted(axis,y)-1,0,len(axis)-2))
    u=(x-axis[i])/(axis[i+1]-axis[i]);v=(y-axis[j])/(axis[j+1]-axis[j])
    a,b,c,d=z[j,i],z[j,i+1],z[j+1,i+1],z[j+1,i]
    return float(a+(b-a)*u+(c-b)*v if u>=v else a+(c-d)*u+(d-a)*v)


def tile_elevation(key):
    import OpenImageIO as oiio
    cache=ROOT/'cache/terrain'
    cache.mkdir(parents=True,exist_ok=True)
    zoom,x,y=key
    path=cache/f'{zoom}-{x}-{y}.png'
    if not path.is_file():
        url=f'https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{zoom}/{x}/{y}.png'
        for attempt in range(3):
            try:
                with urlopen(Request(url,headers={'User-Agent':'VR180-Film/1.0'}),timeout=25) as f:
                    data=f.read()
                if not data.startswith(b'\x89PNG'):
                    raise ValueError('Invalid elevation tile')
                tmp=path.with_suffix('.partial')
                tmp.write_bytes(data)
                tmp.replace(path)
                break
            except OSError:
                if attempt==2:
                    raise
    image=oiio.ImageBuf(str(path)).get_pixels(oiio.UINT8).astype(np.float32)
    if image.shape[:2]!=(256,256):
        raise ValueError(str(path))
    return key, image[:,:,0]*256+image[:,:,1]+image[:,:,2]/256-32768


def prepare():
    # One continuous grid. Pixel spacing grows away from the engineered site.
    t=np.linspace(-1,1,769)
    axis=(10400*t+31600*t**5).astype(np.float32)
    xx,yy=np.meshgrid(axis,axis)
    latitude=math.radians(LATITUDE)
    center_x=0.5+LONGITUDE/360
    center_y=(1-math.asinh(math.tan(latitude))/math.pi)/2
    metres=2*math.pi*RADIUS*math.cos(latitude)
    ew=xx*math.cos(0.39)+yy*math.sin(0.39)
    ns=yy*math.cos(0.39)-xx*math.sin(0.39)
    world_x=center_x+ew/metres
    world_y=center_y-ns/metres
    height=np.zeros_like(xx)
    distance=np.maximum(abs(xx),abs(yy))

    for zoom,mask in [(9,distance>19000),(11,(distance>7600)&(distance<=19000)),(12,distance<=7600)]:
        px=world_x[mask].astype(np.float64)*(256*2**zoom)-0.5
        py=world_y[mask].astype(np.float64)*(256*2**zoom)-0.5
        ix,iy=np.floor(px).astype(int),np.floor(py).astype(int)
        fx,fy=px-ix,py-iy
        offsets=[(0,0,(1-fx)*(1-fy)),(1,0,fx*(1-fy)),(0,1,(1-fx)*fy),(1,1,fx*fy)]
        tiles=set()
        for dx,dy,_ in offsets:
            tiles.update((zoom,int(x),int(y)) for x,y in np.unique(
                np.column_stack(((ix+dx)//256,(iy+dy)//256)),axis=0))
        with ThreadPoolExecutor(max_workers=5) as workers:
            elevation=dict(workers.map(tile_elevation,sorted(tiles)))
        result=np.zeros_like(px)
        for dx,dy,weight in offsets:
            tx,ty=(ix+dx)//256,(iy+dy)//256
            for (_,x,y),data in elevation.items():
                use=(tx==x)&(ty==y)
                result[use]+=data[(iy[use]+dy)%256,(ix[use]+dx)%256]*weight[use]
        height[mask]=result
    if not np.isfinite(height).all() or np.ptp(height)<2500:
        raise ValueError('Incomplete Mont Blanc elevation data')
    dest=ROOT/'assets/argentiere-relief.npz'
    np.savez_compressed(dest,axis=axis,height=height,centre=[LONGITUDE,LATITUDE])
    print('Terrain',dest,'metres',height.min(),height.max(),'grid',height.shape,flush=True)


def horizon_coordinates(axis):
    n=len(axis)
    # Same vertex order and coordinates as the outer edge of the near grid.
    ii=np.r_[np.arange(n),np.full(n-1,n-1),np.arange(n-2,-1,-1),np.zeros(n-2)].astype(int)
    jj=np.r_[np.zeros(n),np.arange(1,n),np.full(n-1,n-1),np.arange(n-2,0,-1)].astype(int)
    border=np.stack((axis[ii],axis[jj]))
    radius=axis[-1]+(FAR_RANGE-axis[-1])*np.linspace(0,1,93)**1.42
    x,y=border[:,None,:]*(radius[None,:,None]/axis[-1])
    ew=x*math.cos(0.39)+y*math.sin(0.39)
    ns=y*math.cos(0.39)-x*math.sin(0.39)
    metres=np.hypot(ew,ns)
    bearing=np.arctan2(ew,ns)
    arc=metres/RADIUS
    lat0,lon0=math.radians(LATITUDE),math.radians(LONGITUDE)
    lat=np.arcsin(math.sin(lat0)*np.cos(arc)+math.cos(lat0)*np.sin(arc)*np.cos(bearing))
    lon=lon0+np.arctan2(np.sin(bearing)*np.sin(arc)*math.cos(lat0),
                         np.cos(arc)-math.sin(lat0)*np.sin(lat))
    return ii,jj,radius,x,y,arc,lat,lon


def sample_regional_tiles(lon,lat,zoom):
    side=2**zoom
    px=(0.5+lon/(2*np.pi))*side*256-0.5
    py=(0.5-np.arcsinh(np.tan(lat))/(2*np.pi))*side*256-0.5
    ix,iy=np.floor(px).astype(int),np.floor(py).astype(int)
    fx,fy=px-ix,py-iy
    corners=[(ix,iy,(1-fx)*(1-fy)),(ix+1,iy,fx*(1-fy)),(ix,iy+1,(1-fx)*fy),(ix+1,iy+1,fx*fy)]
    ids={int(i) for x,y,_ in corners for i in np.unique(x//256+side*(y//256))}
    keys=[(zoom,i%side,i//side) for i in sorted(ids)]
    with ThreadPoolExecutor(max_workers=7) as workers:
        tiles={x+y*side:v for (_,x,y),v in workers.map(tile_elevation,keys)}
    result=np.zeros_like(px)
    for x,y,weight in corners:
        key=x//256+side*(y//256)
        order=np.argsort(key)
        groups=np.split(order,np.flatnonzero(np.diff(key[order]))+1)
        for group in groups:
            result[group]+=tiles[key[group[0]]][y[group]%256,x[group]%256]*weight[group]
    return result,len(tiles)


def prepare_horizon():
    axis=np.load(ROOT/'assets/argentiere-relief.npz')['axis']
    *_,arc,lat,lon=horizon_coordinates(axis)
    data=np.empty_like(arc,dtype=np.float32)
    near=arc*RADIUS<155000
    tile_count=0
    for zoom,mask in ((9,near),(8,~near)):
        data[mask],count=sample_regional_tiles(lon[mask],lat[mask],zoom)
        tile_count+=count
    if not np.isfinite(data).all() or data.max()<3000:
        raise ValueError('Incomplete regional horizon survey')
    out=ROOT/'measurements/alpine-horizon.npz';out.parent.mkdir(exist_ok=True)
    np.savez_compressed(out,elevation=data,centre=(LONGITUDE,LATITUDE),tile_count=tile_count)
    print('Regional horizon survey',data.shape,'tiles',tile_count,'elevations',float(data.min()),float(data.max()),flush=True)
    return out


def distant_relief(stage,terrain,axis,height):
    """Continue the full edge of the local survey to the geodetic horizon."""
    import bpy
    ii,jj,radius,x,y,arc,_,_=horizon_coordinates(axis)
    n=len(axis)
    survey=ROOT/'measurements/alpine-horizon.npz'
    if not survey.is_file():
        prepare_horizon()
    with np.load(survey) as data:
        raised=np.maximum(0,data['elevation'].astype(np.float64))
        if raised.shape!=arc.shape or not np.allclose(data['centre'],(LONGITUDE,LATITUDE)):
            raise ValueError('Regional and local relief use different coordinates')
        tiles=int(data['tile_count'])
    # The two surveys have different sampling rates. Keep every boundary
    # vertex identical and fade their small height discrepancy over 6.5 km.
    u=np.clip((radius-axis[-1])/6500,0,1)
    u=u*u*(3-2*u)
    raised+=(1-u[:,None])*(height[jj,ii]-raised[0])[None,:]
    z=SITE[2]-6+(raised-height[n//2,n//2])-RADIUS*(1-np.cos(arc))
    verts=np.stack((x+SITE[0],y+SITE[1],z),axis=-1).astype(np.float32).reshape(-1,3)
    size=x.shape[1]
    first=np.arange((len(radius)-1)*size,dtype=np.int32).reshape(-1,size)
    nxt=np.roll(first,-1,axis=1)
    corners=np.stack((nxt,first,first+size,nxt+size),axis=-1).ravel()
    mesh=bpy.data.meshes.new('Curved terrain to 430 km · stitched perimeter')
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set('co',verts.ravel())
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set('vertex_index',corners)
    mesh.polygons.add(first.size)
    mesh.polygons.foreach_set('loop_start',np.arange(0,len(corners),4,dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(first.size,dtype=bool))
    mesh.update(calc_edges=True)
    remote=stage.obj('Distant Alpine horizon · 430 km',mesh,terrain.active_material)
    remote['range_from_site_m']=FAR_RANGE
    remote['regional_terrain_tiles']=tiles
    remote['stitched_edge_vertices']=size
    return remote


def build(stage):
    import bpy
    from materials import material
    axis,h,z=local_surface()
    n=len(axis)
    x,y=np.meshgrid(axis,axis)
    vertices=np.stack((x+SITE[0],y+SITE[1],z),axis=-1).astype(np.float32).reshape(-1,3)
    base=np.arange(n*n,dtype=np.int32).reshape(n,n)[:-1,:-1].ravel()
    indices=np.column_stack((base,base+1,base+n+1,base+n)).ravel()
    mesh=bpy.data.meshes.new('Argentière survey · continuous adaptive grid')
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set('co',vertices.ravel())
    mesh.loops.add(len(indices))
    mesh.loops.foreach_set('vertex_index',indices)
    mesh.polygons.add(len(base))
    mesh.polygons.foreach_set('loop_start',np.arange(0,len(indices),4,dtype=np.int32))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(base),dtype=bool))
    dy,dx=np.gradient(z,axis,axis)
    curvature=np.gradient(dx,axis,axis=1)+np.gradient(dy,axis,axis=0)
    shelter=mesh.attributes.new('Topographic shelter','FLOAT','POINT')
    shelter.data.foreach_set('value',np.tanh(190*curvature).astype(np.float32).ravel())
    mesh.update(calc_edges=True)
    mat,g=material('Alpine schist, ice and snow · terrain in world metres')
    geo=g.node('ShaderNodeNewGeometry')
    pos=geo.outputs['Position']
    coord=g.vector('SCALE',pos,0.018)
    scan=g.tile('aerial_rocks_04-Diffuse.jpg',coord)
    # Variable foliation scale and strike break up alpine outcrops. A periodic
    # elevation term paints the same contour stripes onto unrelated mountains.
    fold=g.noise(pos,0.00091,4.3,0.59,0.42)
    bedding=g.vector('ADD',g.vector('MULTIPLY',pos,(0.0015,0.0034,0.0096)),
                     g.vector('SCALE',(2.7,-1.9,3.2),fold))
    grains=g.noise(bedding,1,4.1,0.65,0.75)
    weathered=g.ramp(grains,[(0.20,0.70),(0.45,0.83),(0.74,0.99)])
    gray=g.node('ShaderNodeRGBToBW');g.put(gray.inputs[0],scan)
    mineral=g.vector('ADD',g.vector('SCALE',scan,0.31),g.vector('SCALE',(0.93,0.98,1.06),gray.outputs[0]))
    granite=g.vector('ADD',(0.025,0.031,0.040),g.vector('SCALE',mineral,0.36))
    stone=g.vector('SCALE',granite,weathered)
    nrm=g.node('ShaderNodeSeparateXYZ')
    g.put(nrm.inputs[0],geo.outputs['Normal'])
    alt=g.node('ShaderNodeSeparateXYZ')
    g.put(alt.inputs[0],pos)
    macro=g.noise(pos,0.0019,5,0.64,0.34)
    shelter=g.node('ShaderNodeAttribute');shelter.attribute_name='Topographic shelter'
    altitude=g.math('MINIMUM',0.045,g.math('MAXIMUM',-0.025,g.math('MULTIPLY',g.math('ADD',alt.outputs['Z'],4200),0.000026)))
    windward=g.vector('DOT_PRODUCT',geo.outputs['Normal'],(0.105,-0.067,0))
    snowline=g.math('ADD',g.math('SUBTRACT',nrm.outputs['Z'],windward),altitude)
    snowline=g.math('ADD',snowline,g.math('MULTIPLY',g.math('SUBTRACT',macro,0.5),0.23))
    snowline=g.math('ADD',snowline,g.math('MULTIPLY',shelter.outputs['Fac'],0.115))
    snow=g.ramp(snowline,[(0.72,0),(0.815,0.045),(0.897,0.58),(0.988,0.99)])
    drifts=g.noise(g.vector('MULTIPLY',pos,(0.014,0.004,0.010)),1,3,0.57)
    mix=g.node('ShaderNodeMixRGB','Wind scoured snowfields')
    g.put(mix.inputs[0],snow)
    g.put(mix.inputs[1],stone)
    g.put(mix.inputs[2],g.ramp(drifts,[(0.21,(0.49,0.61,0.69)),(0.53,(0.73,0.80,0.84)),(0.8,(0.87,0.89,0.90))]))
    bs=g.node('ShaderNodeBsdfPrincipled')
    g.put(bs.inputs['Base Color'],mix.outputs[0])
    g.put(bs.inputs['Roughness'],g.tile('aerial_rocks_04-Rough.jpg',coord,True))
    bump=g.node('ShaderNodeBump')
    bump.inputs['Distance'].default_value=0.17
    g.put(bump.inputs['Height'],g.tile('aerial_rocks_04-Displacement.jpg',coord,True))
    g.put(bs.inputs['Normal'],bump.outputs[0])
    g.finish(bs.outputs[0])
    obj=stage.obj('Argentière valley · 84 km of surveyed relief',mesh,mat)
    obj['crs_centre_lon_lat']=[LONGITUDE,LATITUDE]
    obj['source_elevation_range_m']=[float(h.min()),float(h.max())]
    distant_relief(stage,obj,axis,h)
    return obj


if __name__=='__main__':
    prepare()
    prepare_horizon()
