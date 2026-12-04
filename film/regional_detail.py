"""Weld the visible north-facing Alpine survey into the 430 km regional terrain."""
from pathlib import Path

import bpy
import numpy as np

from terrain_detail import connect_edges


def add_regional_survey(obj, source):
    import terrain

    old = obj.data
    axis, local_height, _ = terrain.local_surface()
    _, _, radius, old_x, _, _, _, _ = terrain.horizon_coordinates(axis)
    nr, nk = old_x.shape
    if len(old.vertices) != nr*nk or len(old.polygons) != (nr-1)*nk:
        raise ValueError('The regional survey needs the original 430 km perimeter mesh')
    with np.load(source) as data:
        h = data['elevation_m']
        north, q = data['north_offsets_m'], data['east_per_north']
        j0, j1, k0, k1 = map(int, data['coarse_indices'])
        collar = float(data['collar_m'])
    q0 = old_x[0, k0:k1+1] / axis[-1]
    if h.shape != (len(north),len(q)) or not np.all(np.diff(q0)<0) or not np.all(np.diff(q)<0):
        raise ValueError('Unexpected ordering in the north-facing survey')
    slope, yy = np.meshgrid(q, north)
    xx = slope*yy
    arc = np.hypot(xx,yy)/terrain.RADIUS
    z_new = terrain.SITE[2]-6 + h - local_height[len(axis)//2,len(axis)//2] - terrain.RADIUS*(1-np.cos(arc))
    old_co = np.empty((nr, nk, 3),np.float32)
    old.vertices.foreach_get('co',old_co.ravel())
    # Match the original elevation at the collar. Source and low-detail
    # terrain have independent vertical samples, even at the same latitude.
    j = np.searchsorted(radius,north)-1
    k = np.searchsorted(-q0,-q)-1
    v = ((north-radius[j])/(radius[j+1]-radius[j]))[:,None]
    u = ((q-q0[k])/(q0[k+1]-q0[k]))[None,:]
    i = k+k0
    z_old = old_co[:,:,2]
    below = (1-u)*z_old[j[:,None],i] + u*z_old[j[:,None],i+1]
    above = (1-u)*z_old[j[:,None]+1,i] + u*z_old[j[:,None]+1,i+1]
    base = (1-v)*below+v*above
    edge_dist = np.minimum.reduce((yy-radius[j0], radius[j1]-yy, (q0[0]-slope)*yy, (slope-q0[-1])*yy))
    t = np.clip((edge_dist-collar)/1400,0,1)
    mix = t*t*(3-2*t)
    z = base + (z_new-base)*mix
    keep = np.ones((nr,nk),dtype=bool)
    keep[j0+1:j1,k0+1:k1] = False
    remap = (np.cumsum(keep.ravel(),dtype=np.int32)-1).reshape(keep.shape)
    fair = np.ones((nr-1,nk),dtype=bool)
    fair[j0:j1,k0:k1] = False
    a, b = np.nonzero(fair)
    step = (b+1)%nk
    coarse = np.column_stack((remap[a,step],remap[a,b],remap[a+1,b],remap[a+1,step]))
    keep_count = int(keep.sum())
    idx = (keep_count+np.arange(z.size,dtype=np.int32)).reshape(z.shape)
    inside = np.stack((idx[:-1,1:],idx[:-1,:-1],idx[1:,:-1],idx[1:,1:]),axis=-1).reshape(-1,4)
    coords = np.concatenate((old_co[keep], np.stack((xx+terrain.SITE[0], yy+terrain.SITE[1], z),axis=-1).reshape(-1,3))).astype(np.float32)
    chains = ((remap[j0,k0:k1+1],idx[0],-q0,-q), (remap[j0:j1+1,k1],idx[:,-1],radius[j0:j1+1],north),
              (remap[j1,k0:k1+1],idx[-1],-q0,-q), (remap[j0:j1+1,k0],idx[:,0],radius[j0:j1+1],north))
    join = np.array([triangle for outer,inner,lo,hi in chains for triangle in connect_edges(outer,inner,lo,hi)],np.int32)
    # The collar is a four-sided frustum. Choose winding in world XY so
    # each outward-facing terrain normal points up on all four sides.
    points = coords[join,:2].astype(np.float64)
    ab, ac = points[:,1]-points[:,0], points[:,2]-points[:,0]
    area = ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
    if np.min(abs(area)) < .01:
        raise ValueError('Degenerate collar triangle')
    join[area<0] = join[area<0,::-1]
    quads = np.concatenate((coarse,inside)).astype(np.int32)
    indices = np.r_[quads.ravel(),join.ravel()]
    starts = np.r_[np.arange(0,quads.size,4,dtype=np.int32), quads.size+np.arange(0,join.size,3,dtype=np.int32)].astype(np.int32)
    mesh = bpy.data.meshes.new('Alpine horizon · GLO-30 relief and welded regional collar')
    mesh.vertices.add(len(coords))
    mesh.vertices.foreach_set('co',coords.ravel())
    mesh.loops.add(len(indices))
    mesh.loops.foreach_set('vertex_index',indices)
    mesh.polygons.add(len(starts))
    mesh.polygons.foreach_set('loop_start',starts)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(starts),dtype=bool))
    for mat in old.materials:
        mesh.materials.append(mat)
    mesh.update(calc_edges=True)
    if mesh.validate() or not np.array_equal(coords[:nk],old_co[0]):
        raise ValueError('The regional mesh or its shared foreground perimeter changed unexpectedly')
    obj.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)
    obj['regional_survey'] = Path(source).name
    obj['regional_survey_tiles'] = 3
    obj['regional_survey_vertices'] = int(z.size)
    obj['regional_survey_collar_triangles'] = len(join)
    obj['regional_north_range_m'] = north[[0,-1]].tolist()
    obj['regional_north_spacing_m'] = float(north[1]-north[0])
    obj['regional_cross_spacing_m'] = (abs(q[1]-q[0])*north[[0,-1]]).tolist()
    obj['previous_radial_spacing_m'] = np.percentile(np.diff(radius[j0:j1+1]),[0,50,100]).tolist()
    obj['regional_elevation_change_abs_percentiles_m'] = np.percentile(abs(z-base),[50,90,99,100]).tolist()
    return obj
