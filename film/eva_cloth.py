"""Fit the tethered EMU and model compression folds in its original thermal garment."""
import hashlib

import bmesh
import numpy as np


def fit_working_suit(suit,registration):
    mesh=suit.data
    mesh.calc_loop_triangles()
    triangles=np.empty((len(mesh.loop_triangles),3),np.int32)
    mesh.loop_triangles.foreach_get('vertices',triangles.ravel())
    with np.load(registration,allow_pickle=False) as source:
        if hashlib.sha256(triangles.astype('<i4').tobytes()).hexdigest()!=str(source['topology_sha256']):
            raise ValueError('The registered NASA suit topology has changed')
        roles=source['face_role']
    if len(roles)!=len(mesh.polygons):raise ValueError('Expected the original triangulated EMU')
    bm=bmesh.new();bm.from_mesh(mesh);bm.faces.ensure_lookup_table()
    group=bm.faces.layers.int.new('EMU assembly and garment')
    remove=[]
    for face,role in zip(bm.faces,roles):
        face[group]=int(role)
        if role==1:remove.append(face)
    bmesh.ops.delete(bm,geom=remove,context='FACES')
    textile=[f for f in bm.faces if 2<=f[group]<=6]
    bm.verts.index_update()
    fabric_vertices=sorted({v for face in textile for v in face.verts},key=lambda v:v.index)
    bmesh.ops.remove_doubles(bm,verts=fabric_vertices,dist=0.000001)
    # The imported trousers have long thigh triangles. Add real vertices on
    # their fabric so raking light and the silhouette can resolve an actual fold.
    for _ in range(3):
        edges={e for f in bm.faces if 2<=f[group]<=6 and
               (f[group]!=4 or min(v.co.z for v in f.verts)<1.17) for e in f.edges if e.calc_length()>.024}
        if not edges:break
        bm.edges.index_update()
        bmesh.ops.subdivide_edges(bm,edges=sorted(edges,key=lambda e:e.index),cuts=1,use_grid_fill=True)
    bm.normal_update()
    bm.verts.index_update();bm.verts.ensure_lookup_table()
    all_points=np.array([v.co[:] for v in bm.verts],float)
    for role in range(2,7):
        category=[f for f in bm.faces if f[group]==role]
        indices=np.array(sorted({v.index for f in category for v in f.verts}),dtype=int)
        if not len(indices):raise ValueError('The thermal garment lost a source panel')
        # Designate boundaries shared with rigid rings as fixed circumferences.
        pos=all_points[indices];moved=garment_relief(pos,role)
        for i,point in zip(indices,moved):bm.verts[int(i)].co=point.tolist()
        for f in category:f.smooth=True
    bm.normal_update();bm.to_mesh(mesh);bm.free();mesh.update()
    suit['archive_faces_removed']=len(remove)
    suit['garment_faces_after_fitting']=len(mesh.polygons)
    suit['outfit']='Tethered EVA with the original NASA life-support backpack, free gloves and modelled thermal garment'


def soft(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)


def garment_relief(points,role):
    points=points.copy()
    if role==4:
        # A hard upper torso joins two soft trouser legs. Resolve their
        # separate centrelines below the waist without deforming the HUT.
        lateral=points[:,0]*.960-points[:,1]*.280
        for select in (lateral<-.024,lateral>=-.024):
            if np.any(select):points[select]=folds(points[select],role)
        return points
    return folds(points,role)


def folds(points,role):
    sleeves=role in (2,3)
    if sleeves:
        # The outer sleeves turn forward and down from each shoulder toward
        # the wrist bearing. Split axial and cross-section coordinates there.
        axis=np.array((-.21,.73,-.65) if role==2 else (.40,.70,-.59),float)
        axis/=np.linalg.norm(axis)
    else:axis=np.array((0.,0.,1.))
    e1=np.cross(axis,[0,1,0]);e1/=np.linalg.norm(e1);e2=np.cross(axis,e1)
    axial=points@axis;a=points@e1;b=points@e2
    levels=np.linspace(axial.min(),axial.max(),17);width=(levels[-1]-levels[0])/11
    centres=[]
    for k in levels:
        active=abs(axial-k)<width
        centres.append([(np.quantile(q[active],.05)+np.quantile(q[active],.95))*.5 for q in (a,b)])
    centres=np.array(centres)
    da=a-np.interp(axial,levels,centres[:,0]);db=b-np.interp(axial,levels,centres[:,1]);phi=np.arctan2(db,da)
    radius=np.maximum(.018,np.hypot(da,db));radial=(da[:,None]*e1+db[:,None]*e2)/radius[:,None]
    span=max(.010,levels[-1]-levels[0]);u=(axial-levels[0])/span
    if sleeves:
        envelope=soft(u/.16)*soft((1-u)/.15)
        activity=.36+.64*np.exp(-((u-.56)/.31)**2)
        course=.067 if role==2 else .061
    elif role==4:
        z=points[:,2];envelope=soft((z-.585)/.08)*soft((1.00-z)/.14)
        activity=.36+.64*np.exp(-((z-.74)/.15)**2);course=.086
    else:
        z=points[:,2];envelope=soft((z-.15)/.055)*soft((.595-z)/.045)
        activity=.31+.69*np.exp(-((z-.49)/.13)**2);course=.067
    # Offset adjacent creases around the limb, braid their angles and let
    # individual ridges die out, as in the gathered outer thermal cover.
    phase=axial*(2*np.pi/course)+1.25*np.sin(phi-5.7*axial)+.45*np.sin(2*phi+7.3*axial)+.63*role
    phase2=axial*(2*np.pi/(course*1.64))-1.35*np.sin(phi-9*axial)
    crest=np.exp(-((np.arctan2(np.sin(phase),np.cos(phase)))/.79)**2)
    trough=np.exp(-((np.arctan2(np.sin(phase-.99),np.cos(phase-.99)))/.59)**2)
    stretch=.36+.64*(.5+.5*np.cos(phi+13.5*axial+.5*np.sin(3*phi)))
    amplitude=.015 if sleeves else (.009 if role==4 else .012)
    delta=amplitude*envelope*activity*(stretch*crest-.41*trough+.21*np.sin(phase2)+.12*np.cos(2*phi-10*axial))
    return points+delta[:,None]*radial
