"""Bake direction-dependent thin-disk intersections in a Schwarzschild spacetime.

One integration per ray impact angle suffices by spherical symmetry. Each sky
direction then tests equatorial crossings in its own orbital plane. Distances
are in GM/c². The shader supplies a moving emissive gas texture at render time.
"""
from pathlib import Path
import math
import numpy as np
import OpenImageIO as oiio

from materials import ASSETS


def photon_paths():
    radius=27.0
    angles=np.linspace(0.00001,math.pi-0.00001,12289)
    step=0.004
    u=np.full_like(angles,1/radius)
    speed=math.sqrt(1-2/radius)/radius/np.tan(angles)
    limit=math.ceil(5*math.pi/step)
    table=np.zeros((limit+1,len(angles)),np.float32)
    end=np.full_like(u,limit*step)
    escaped=np.zeros(u.shape,bool)
    active=np.ones(u.shape,bool)
    table[0]=u
    for j in range(1,limit+1):
        if not np.any(active):
            break
        i=np.flatnonzero(active)
        old=u[i]
        v=speed[i]
        a=3*old*old-old
        new=old+step*v+0.5*step**2*a
        speed[i]=v+0.5*step*(a+3*new*new-new)
        hit=(new>=0.5)|(new<=0)
        if np.any(hit):
            ix=i[hit]
            edge=np.where(new[hit]<=0,0,0.5)
            end[ix]=(j-1+(edge-old[hit])/(new[hit]-old[hit]))*step
            escaped[ix]=new[hit]<=0
            active[ix]=False
        u[i]=np.clip(new,0,0.5)
        table[j,i]=u[i]
    return angles,step,table,end,escaped


def open_output(path,w,h):
    out=oiio.ImageOutput.create(str(path))
    spec=oiio.ImageSpec(w,h,3,oiio.HALF)
    spec.attribute('compression','zip')
    if not out.open(str(path),spec):
        raise RuntimeError(out.geterror())
    return out


def make_maps():
    names=['lensed-stars.exr','disk-intersections.exr']
    destinations=[ASSETS/name for name in names]
    if all(p.is_file() and p.stat().st_size>100000 for p in destinations):
        return
    source=oiio.ImageInput.open(str(ASSETS/'star-map.jpg'))
    if not source:
        raise RuntimeError(oiio.geterror())
    image=source.read_image(oiio.UINT8)
    source.close()
    h,w=image.shape[:2]
    angles,step,radii,end,escaped=photon_paths()
    temp=[p.with_name(p.stem+'.partial.exr') for p in destinations]
    sky,disk=[open_output(p,w,h) for p in temp]
    direction=np.array([0.035,1.0,0.055])
    direction/=np.linalg.norm(direction)
    outward=-direction
    normal=np.array([-0.08,-0.31,0.95]); normal/=np.linalg.norm(normal)
    east=np.cross(normal,outward); east/=np.linalg.norm(east)
    tangent=np.cross(normal,east)
    lng=(0.5-(np.arange(w)+0.5)/w)*math.tau
    cx,sy=np.cos(lng),np.sin(lng)
    for y in range(0,h,16):
        yn=min(h,y+16)
        lat=math.pi*(0.5-(np.arange(y,yn)+0.5)/h)
        z=np.broadcast_to(np.sin(lat)[:,None],(yn-y,w))
        ray=np.stack([np.cos(lat)[:,None]*cx,np.cos(lat)[:,None]*sy,z],axis=-1)
        cos_a=np.clip(ray@direction,-1,1)
        alpha=np.arccos(cos_a)
        axis=(ray-cos_a[...,None]*direction)/np.maximum(1e-10,np.sin(alpha))[...,None]
        af=np.clip((alpha-angles[0])/(angles[-1]-angles[0])*(len(angles)-1),0,len(angles)-1.001)
        ai=af.astype(np.int32); mix=af-ai
        ending=end[ai]*(1-mix)+end[ai+1]*mix
        direction_out=outward*np.cos(ending)[...,None]+axis*np.sin(ending)[...,None]
        xx=((0.5-np.arctan2(direction_out[...,1],direction_out[...,0])/math.tau)*w-0.5)%w
        yy=np.clip((0.5-np.arcsin(np.clip(direction_out[...,2],-1,1))/math.pi)*h-0.5,0,h-1.001)
        x0=xx.astype(np.int32); y0=yy.astype(np.int32)
        tx=(xx-x0)[...,None]; ty=(yy-y0)[...,None]
        col=((image[y0,x0,:3]*(1-tx)+image[y0,(x0+1)%w,:3]*tx)*(1-ty)
             +(image[y0+1,x0,:3]*(1-tx)+image[y0+1,(x0+1)%w,:3]*tx)*ty)/255
        col=np.where(col<=0.04045,col/12.92,((col+0.055)/1.055)**2.4)
        col*=escaped[np.rint(af).astype(np.int32)][...,None]
        hits=np.zeros(ray.shape,np.float32)
        first=np.arctan2(-outward@normal,axis@normal)%math.pi
        for k in range(4):
            phi=first+k*math.pi
            fi_float=np.minimum(phi/step,radii.shape[0]-1.001)
            fi=fi_float.astype(np.int32); d=fi_float-fi
            u0=radii[fi,ai]*(1-mix)+radii[fi,ai+1]*mix
            u1=radii[fi+1,ai]*(1-mix)+radii[fi+1,ai+1]*mix
            r=1/np.maximum(0.0001,u0*(1-d)+u1*d)
            valid=(phi<ending)&(r>=6.0)&(r<25)&(hits[...,2]==0)
            n=outward*np.cos(phi)[...,None]+axis*np.sin(phi)[...,None]
            az=np.arctan2(n@tangent,n@east)/math.tau+0.5
            boost=np.sqrt(np.maximum(0.01,1-3/r))/(1-(np.cross(normal,n)@outward)/np.sqrt(np.maximum(2.01,r-2)))
            power=5.6*(8/np.maximum(r,6))**2.45*boost**3
            power*=np.clip((25-r)/4,0,1)*np.clip((r-6)/0.6,0,1)
            hits[...,0][valid]=r[valid]/25
            hits[...,1][valid]=az[valid]
            hits[...,2][valid]=np.maximum(0.00001,power[valid])
            col[valid]*=0.07
        if not sky.write_scanlines(y,yn,0,np.asarray(col,dtype=np.float16)):
            raise RuntimeError(sky.geterror())
        if not disk.write_scanlines(y,yn,0,np.asarray(hits,dtype=np.float16)):
            raise RuntimeError(disk.geterror())
    sky.close(); disk.close()
    for src,dst in zip(temp,destinations):
        src.replace(dst)
