"""Replace a measured patch of the original mountain mesh with a finer, welded survey."""
from pathlib import Path
import math

import bpy
import numpy as np


def connect_edges(outer,inner,along_outer,along_inner):
    """Triangulate one strip, reusing every vertex of both boundary chains."""
    triangles=[]
    i=j=0
    while i+1<len(outer) or j+1<len(inner):
        if j+1==len(inner) or (i+1<len(outer) and along_outer[i+1]<=along_inner[j+1]):
            triangles.append((outer[i],outer[i+1],inner[j]))
            i+=1
        else:
            triangles.append((outer[i],inner[j+1],inner[j]))
            j+=1
    return triangles


def add_foreground_survey(obj,source):
    import terrain
    old=obj.data
    axis,base_height,prepared=terrain.local_surface()
    count=len(axis)
    assert len(old.vertices)==count*count and len(old.polygons)==(count-1)**2
    with np.load(source) as atlas:
        grid=atlas['elevation_m']
        left,bottom,right,top=atlas['mercator_bounds']
        spacing=float(atlas['spacing_mercator_m'])
        i0,i1,j0,j1=map(int,atlas['coarse_indices'])
    xmin,xmax=axis[[i0,i1]].astype(float)
    ymin,ymax=axis[[j0,j1]].astype(float)
    # Leave room to join the 4 m interior to the 30–54 m perimeter.
    # A 4 m collar produces long, narrow facets along a coarse boundary.
    margin=24.
    fx=np.linspace(xmin+margin,xmax-margin,1+round((xmax-xmin-2*margin)/4))
    fy=np.linspace(ymin+margin,ymax-margin,1+round((ymax-ymin-2*margin)/4))
    xx,yy=np.meshgrid(fx,fy)
    c,s=math.cos(.39),math.sin(.39)
    lat=math.radians(terrain.LATITUDE)
    east=terrain.RADIUS*math.radians(terrain.LONGITUDE)+(c*xx+s*yy)/math.cos(lat)
    north=terrain.RADIUS*math.log(math.tan(math.pi/4+lat/2))+(-s*xx+c*yy)/math.cos(lat)
    px=(east-left)/spacing-.5
    py=(top-north)/spacing-.5
    ix,iy=px.astype(int),py.astype(int)
    assert ix.min()>=0 and iy.min()>=0 and ix.max()+1<grid.shape[1] and iy.max()+1<grid.shape[0]
    u,v=px-ix,py-iy
    heights=(1-v)*((1-u)*grid[iy,ix]+u*grid[iy,ix+1])+v*((1-u)*grid[iy+1,ix]+u*grid[iy+1,ix+1])
    surveyed=terrain.prepared_ground(xx,yy,heights,base_height[count//2,count//2])
    i=np.searchsorted(axis,xx)-1
    j=np.searchsorted(axis,yy)-1
    u=(xx-axis[i])/(axis[i+1]-axis[i])
    v=(yy-axis[j])/(axis[j+1]-axis[j])
    z00,z10,z01,z11=prepared[j,i],prepared[j,i+1],prepared[j+1,i],prepared[j+1,i+1]
    previous=np.where(u>=v,z00+u*(z10-z00)+v*(z11-z10),z00+v*(z01-z00)+u*(z11-z01))
    edge=np.minimum(np.minimum(xx-xmin,xmax-xx),np.minimum(yy-ymin,ymax-yy))
    t=np.clip((edge-margin)/345,0,1)
    blend=t*t*(3-2*t)
    fine=previous+(surveyed-previous)*blend
    difference=fine-previous
    # Keep the shelter measurement at terrain scale on both meshes (~32 m).
    pad=8
    padded=np.pad(fine,pad,mode='edge')
    curvature=(padded[pad:-pad,2*pad:]+padded[pad:-pad,:-2*pad]-2*fine)/(pad*(fx[1]-fx[0]))**2
    curvature+=(padded[2*pad:,pad:-pad]+padded[:-2*pad,pad:-pad]-2*fine)/(pad*(fy[1]-fy[0]))**2
    old_co=np.empty((len(old.vertices),3),np.float32)
    old.vertices.foreach_get('co',old_co.ravel())
    old_shelter=np.empty(len(old.vertices),np.float32)
    old.attributes['Topographic shelter'].data.foreach_get('value',old_shelter)
    field=old_shelter.reshape(count,count)
    a,b,c,d=field[j,i],field[j,i+1],field[j+1,i],field[j+1,i+1]
    previous_shelter=np.where(u>=v,a+u*(b-a)+v*(d-b),a+v*(c-a)+u*(d-c))
    shelter=previous_shelter+(np.tanh(190*curvature)-previous_shelter)*blend
    old_index=np.arange(count**2).reshape(count,count)
    keep_points=np.ones((count,count),dtype=bool)
    keep_points[j0+1:j1,i0+1:i1]=False
    keep_flat=keep_points.ravel()
    remap=(np.cumsum(keep_flat,dtype=np.int32)-1).reshape(count,count)
    coarse_face0=old_index[:-1,:-1]
    keep_faces=np.ones(coarse_face0.shape,dtype=bool)
    keep_faces[j0:j1,i0:i1]=False
    cf=coarse_face0[keep_faces]
    coarse_quads=remap.ravel()[np.stack((cf,cf+1,cf+count+1,cf+count),axis=1)]
    coarse_count=int(keep_flat.sum())
    new_index=np.arange(fine.size,dtype=np.int32).reshape(fine.shape)+coarse_count
    fine_quads=np.stack((new_index[:-1,:-1],new_index[:-1,1:],new_index[1:,1:],new_index[1:,:-1]),axis=-1).reshape(-1,4)
    join=[]
    sx,sy=axis[i0:i1+1].astype(float),axis[j0:j1+1].astype(float)
    for outer,inner,ax,bx in [(remap[j0,i0:i1+1],new_index[0],sx,fx),(remap[j0:j1+1,i1],new_index[:,-1],sy,fy),
                             (remap[j1,i0:i1+1][::-1],new_index[-1,::-1],-sx[::-1],-fx[::-1]),
                             (remap[j0:j1+1,i0][::-1],new_index[::-1,0],-sy[::-1],-fy[::-1])]:
        join.extend(connect_edges(outer,inner,ax,bx))
    triangles=np.asarray(join,np.int32)
    quads=np.concatenate((coarse_quads,fine_quads))
    coords=np.concatenate((old_co[keep_flat],np.stack((xx+terrain.SITE[0],yy+terrain.SITE[1],fine),axis=-1).reshape(-1,3))).astype(np.float32)
    indices=np.concatenate((quads.ravel(),triangles.ravel())).astype(np.int32)
    starts=np.concatenate((np.arange(0,quads.size,4,dtype=np.int32),quads.size+np.arange(0,triangles.size,3,dtype=np.int32)))
    mesh=bpy.data.meshes.new('Argentière · French four-metre foreground survey')
    mesh.vertices.add(len(coords));mesh.vertices.foreach_set('co',coords.ravel())
    mesh.loops.add(len(indices));mesh.loops.foreach_set('vertex_index',indices)
    mesh.polygons.add(len(starts));mesh.polygons.foreach_set('loop_start',starts)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(starts),dtype=bool))
    attr=mesh.attributes.new('Topographic shelter','FLOAT','POINT')
    attr.data.foreach_set('value',np.r_[old_shelter[keep_flat],shelter.ravel()].astype(np.float32))
    for mat in old.materials:
        mesh.materials.append(mat)
    mesh.update(calc_edges=True)
    if mesh.validate(verbose=True):
        raise ValueError('Refined topology required a correction')
    # Save the original outer perimeter after interior vertices have been
    # renumbered so the regional seam can be measured on the built mesh.
    perimeter=np.r_[remap[0,:],remap[1:,-1],remap[-1,-2::-1],remap[-2:0:-1,0]]
    obj['survey_perimeter_vertices']=perimeter.tolist()
    obj.data=mesh
    if old.users==0:
        bpy.data.meshes.remove(old)
    obj['foreground_survey']=Path(source).name
    obj['foreground_spacing_m']=[float(fx[1]-fx[0]),float(fy[1]-fy[0])]
    obj['foreground_coverage_m']=[xmax-xmin,ymax-ymin]
    obj['foreground_height_change_p50_p95_max_m']=np.quantile(np.abs(difference[blend>.999]),[.5,.95,1]).tolist()
