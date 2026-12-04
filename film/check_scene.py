"""Check evaluated scene geometry and export directions for the spatial score."""
from pathlib import Path
import itertools
import json
import math
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from render_frames import cut_camera
SPEC=json.loads((ROOT/'timeline.json').read_text(encoding='utf-8'))


def interval(values):
    points=list(values)
    return (Vector([min(v[k] for v in points) for k in range(3)]),
            Vector([max(v[k] for v in points) for k in range(3)]))


def in_box(v,lo,hi):
    return all(lo[i]+1e-5<v[i]<hi[i]-1e-5 for i in range(3))


def station_clearance():
    scene=bpy.data.scenes['flyby']
    bpy.context.window.scene=scene
    scene.frame_set(3331)
    root=bpy.data.objects['Asterion Station · assembly']
    shuttle=bpy.data.objects['Courier 07 · flight envelope']
    moving=set(shuttle.children_recursive)
    station=set(root.children_recursive)
    graph=bpy.context.evaluated_depsgraph_get()
    suit=scene.objects['EMU exterior inspection · NASA']
    sole=suit.matrix_world@Vector(suit['registered_sole_local_m'])
    glove=suit.matrix_world@Vector(suit['registered_glove_local_m'])
    plate_surface=scene.objects['Boot plate'].matrix_world@Vector((0,0,.032))
    handgrip=scene.objects['Gloved equipment grip'].matrix_world.translation
    if (sole-plate_surface).length>.002 or (glove-handgrip).length>.002:
        raise ValueError('A boot or glove has lost contact with the station equipment')
    inv=root.matrix_world.inverted()
    craft_inv=shuttle.matrix_world.inverted()
    front=-1e6; craft_radius=0
    for inst in graph.object_instances:
        geo=inst.object
        if geo.type!='MESH':
            continue
        owner=inst.parent.original if inst.is_instance and inst.parent else geo.original
        if owner not in station:
            continue
        if owner in moving:
            transform=craft_inv@inst.matrix_world
            craft_radius=max(craft_radius,max((transform@Vector(p)).length for p in geo.bound_box))
        else:
            transform=inv@inst.matrix_world
            front=max(front,max((transform@Vector(p)).z for p in geo.bound_box))
    # The sole moving station parts are both rings, rotating about local Z.
    # A Bézier segment stays inside the convex hull of its control points.
    anim=shuttle.animation_data
    bag=anim.action.layers[0].strips[0].channelbag(anim.action_slot)
    curve=next(f for f in bag.fcurves if f.data_path=='location' and f.array_index==2)
    knots=curve.keyframe_points
    controls=[k.co.y for k in knots]+[k.handle_right.y for k in knots[:-1]]+[k.handle_left.y for k in knots[1:]]
    gap=min(controls)-craft_radius-front
    if gap<=0.5:
        raise ValueError(f'Courier/station axial separation {gap:.3f} m')
    return {'all_times_axial_lower_bound_m':round(gap,4),'structure_front_m':round(front,4),
            'courier_envelope_m':round(craft_radius,4),'regression_seconds':37}


def elevator_clearance():
    scene=bpy.data.scenes['elevator']
    bpy.context.window.scene=scene
    scene.frame_set(72*90+1)
    shaft=bpy.data.objects['Equatorial lift · guide assembly']
    car=bpy.data.objects['Lift carriage 01']
    moving={o for o in car.children_recursive if o.type=='MESH'}
    fixed=[o for o in shaft.children_recursive if o.type=='MESH' and o not in moving]
    inv=shaft.matrix_world.inverted()
    rise=44.0
    boxes=[]
    face_ids=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    for part in moving:
        matrix=inv@part.matrix_world
        lo,hi=interval(matrix@Vector(v) for v in part.bound_box)
        hi.z+=rise
        corners=[Vector(v) for v in itertools.product(*zip(lo,hi))]
        boxes.append((part.name,lo,hi,corners,BVHTree.FromPolygons(corners,face_ids)))
    tested=0
    for fixed_obj in fixed:
        matrix=inv@fixed_obj.matrix_world
        bounds=interval(matrix@Vector(v) for v in fixed_obj.bound_box)
        candidates=[b for b in boxes if all(bounds[0][i]<=b[2][i] and bounds[1][i]>=b[1][i] for i in range(3))]
        if not candidates:
            continue
        verts=[matrix@v.co for v in fixed_obj.data.vertices]
        tree=BVHTree.FromPolygons(verts,[p.vertices[:] for p in fixed_obj.data.polygons])
        for name,lo,hi,corners,sweep in candidates:
            if name.startswith('Guide bogie') and fixed_obj.name.startswith('Carriage guide rail'):
                continue
            tested+=1
            if sweep.overlap(tree) or any(in_box(v,lo,hi) for v in verts):
                raise ValueError(f'Elevator swept solid: {name} / {fixed_obj.name}')
            point=corners[0]
            nearest,normal,_,_=tree.find_nearest(point)
            if nearest is not None and (point-nearest).dot(normal)<-1e-4:
                raise ValueError(f'Elevator containment: {name} / {fixed_obj.name}')
    return {'checked_static_meshes':len(fixed),'moving_meshes':len(moving),
            'narrow_phase_pairs':tested,'travel_m':rise}


def camera_check_and_directions():
    tracks={name:[] for name in ('courier','lift','engine','disk','monolith')}
    emitters={'dawn':{'courier':'Courier 07 · flight envelope'},'flyby':{'courier':'Courier 07 · flight envelope'},
              'elevator':{'lift':'Lift carriage 01','engine':'Planetary Engine · ground installation'},
              'rings':{},'horizon':{'disk':None},'monolith':{'monolith':'Monolith · 1 to 4 to 9'}}
    angles=[Vector((x,y,z)).normalized() for x,y,z in itertools.product((-1,0,1),repeat=3) if x or y or z]
    pose_count=0
    for shot in SPEC['shots']:
        scene=bpy.data.scenes[shot['id']]
        bpy.context.window.scene=scene
        regular=range(shot['start']*90,shot['end']*90,45)
        # Preserve the direction on either side of an editorial camera cut.
        # Otherwise interpolation would pan the engine before the picture cuts.
        cut_edges=[f for t in shot.get('cuts',[]) for f in (t*90-1,t*90)]
        sample_frames=sorted({*regular,*cut_edges,shot['end']*90-1})
        for frame in sample_frames:
            scene.frame_set(frame+1)
            cut_camera(scene,frame+1)
            cam=scene.camera
            origin=cam.matrix_world.translation
            rotation=cam.matrix_world.to_quaternion()
            graph=bpy.context.evaluated_depsgraph_get()
            for eye in (-0.032,0.032):
                head=origin+rotation@Vector((eye,0,0))
                for direction in angles:
                    hit,_,_,_,obj,_=scene.ray_cast(graph,head,direction,distance=1.5)
                    if hit:
                        raise ValueError(f'Camera clearance at {frame/90:.3f}s: {obj.name}')
            for name,object_name in emitters[shot['id']].items():
                point=(bpy.data.objects[object_name].matrix_world.translation
                       if object_name else Vector((3.5,100,5.5)))
                direction=(rotation.inverted()@(point-origin)).normalized()
                tracks[name].append([round(frame/90,6),-direction.z,-direction.x,direction.y])
            pose_count+=1
    return tracks,pose_count


def carriage_sightlines():
    scene=bpy.data.scenes['elevator'];bpy.context.window.scene=scene
    car=bpy.data.objects['Lift carriage 01']
    moving={o.name for o in car.children_recursive}|{car.name}
    visible=[]
    cuts=next(s['cuts'] for s in SPEC['shots'] if s['id']=='elevator')
    for frame in range((cuts[0] if len(cuts)>2 else 75)*90,84*90,45):
        scene.frame_set(frame+1);cut_camera(scene,frame+1)
        deps=bpy.context.evaluated_depsgraph_get();eye=scene.camera.matrix_world.translation
        count=0
        for x,y in ((0,0),(-1,-1),(1,-1),(-1,1),(1,1)):
            target=car.matrix_world@Vector((x,y,2.67));ray=target-eye
            hit,_,_,_,ob,_=scene.ray_cast(deps,eye,ray.normalized(),distance=ray.length+0.15)
            count+=int(not hit or ob.name in moving)
        visible.append([frame/90,count])
    if any(a[1]==0 and b[1]==0 for a,b in zip(visible,visible[1:])):
        raise ValueError('The guidework obscures the numbered carriage throughout adjacent inspections')
    return {'roof_points_per_pose':5,'visible_by_second':visible}


def guide_fastener_contacts(scene):
    """Measure the bolt–strap–panel overlaps on both complete guide crowns."""
    shaft=scene.objects['Equatorial lift · guide assembly']
    frames=[o for o in shaft.children if o.name.startswith('Guide frame ')]
    if len(frames)!=2:raise ValueError('Expected the two principal guide crowns')
    count=0;minimum=float('inf')
    for frame in frames:
        panels=[o for o in frame.children if o.name.startswith('Replaceable ring panel')]
        kits={o.name.split(' · ')[1].split('.')[0]:o for o in frame.children if o.name.startswith('Plant equipment · ')}
        if len(panels)!=16 or not {'silver','carbon'}<=kits.keys():
            raise ValueError(f'Missing panel hardware on {frame.name}')
        trees={}
        for ob in [*panels,kits['silver'],kits['carbon']]:
            matrix=frame.matrix_world.inverted()@ob.matrix_world
            mesh=ob.data
            trees[ob]=BVHTree.FromPolygons([matrix@v.co for v in mesh.vertices],[p.vertices[:] for p in mesh.polygons])
        for panel in panels:
            angle=panel.rotation_euler.z
            radial=Vector((math.cos(angle),math.sin(angle),0))
            tangent=Vector((-radial.y,radial.x,0))
            for y in (-1.77,-.77,.77,1.77):
                for z in (-.105,.345):
                    here=tangent*y+Vector((0,0,z))
                    def section(ob):
                        low=trees[ob].ray_cast(here+14*radial,radial,2.7)[3]
                        high=trees[ob].ray_cast(here+16.7*radial,-radial,2.7)[3]
                        if low is None or high is None:raise ValueError(f'A loose guide fastener faces {panel.name}')
                        return 14+low,16.7-high
                    plate,strap,stud=map(section,(panel,kits['silver'],kits['carbon']))
                    penetration=min(plate[1]-strap[0],strap[1]-stud[0])
                    if penetration<.012:raise ValueError(f'Guide fastener does not seat in {panel.name}')
                    minimum=min(minimum,penetration);count+=1
    stray=[o.name for o in shaft.children_recursive if o.name.startswith('Plant equipment · ') and o.parent not in frames]
    if stray:raise ValueError('Guide hardware has no attached crown')
    return {'checked_bolts':count,'guide_levels_m':sorted(round(o.location.z) for o in frames),
            'minimum_seated_overlap_m':minimum}


def roller_contact(scene):
    # Sample the actual tread and track surfaces at both ends of the lift.
    shaft=scene.objects['Equatorial lift · guide assembly']
    car=scene.objects['Lift carriage 01']
    rollers=[o for o in car.children if o.name.startswith('Guide bogie')]
    rails=[o for o in shaft.children if o.name.startswith('Carriage guide rail')]
    if len(rollers)!=4 or len(rails)!=2:raise ValueError('Incomplete carriage guidance')
    distances=[]
    for frame in (72*90+1,90*90):
        scene.frame_set(frame)
        for roll in rollers:
            axle=roll.matrix_world.translation
            track=min(rails,key=lambda r:abs(r.matrix_world.translation.x-axle.x))
            direction=Vector((0,1,0))
            hits=[]
            for ob,origin,ray in ((roll,axle+.60*direction,-direction),(track,axle,direction)):
                transform=ob.matrix_world.inverted()
                ok,point,_,_=ob.ray_cast(transform@origin,(transform.to_3x3()@ray).normalized())
                if not ok:raise ValueError(f'Unable to measure {ob.name} at its running contact')
                hits.append(ob.matrix_world@point)
            distances.append((hits[1]-hits[0]).dot(direction))
    if max(map(abs,distances))>.003:raise ValueError(f'Bogie tread clears or penetrates its track: {distances}')
    return {'rollers':len(rollers),'track_rails':len(rails),'max_abs_contact_gap_m':max(map(abs,distances))}


def regional_survey_mesh(far):
    import numpy as np
    mesh=far.data
    used=np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('edge_index',used)
    count=np.bincount(used,minlength=len(mesh.edges))
    boundary=int(np.count_nonzero(count==1))
    expected=2*far['stitched_edge_vertices']
    if boundary!=expected or min(count)!=1 or max(count)!=2:
        raise ValueError('A regional terrain seam is open or overlaps itself')
    spacing=far['regional_north_spacing_m']
    if not 90<spacing<110 or far['regional_survey_tiles']!=3 or far['regional_survey_vertices']<580000:
        raise ValueError('The measured regional ridge band is absent')
    return {'regional_vertices':far['regional_survey_vertices'],'open_edges':boundary,
            'coarse_mesh_boundary_edges':expected,'source_tiles':far['regional_survey_tiles'],
            'north_spacing_m':spacing,'cross_spacing_m':list(far['regional_cross_spacing_m'])}


def guide_cover_contacts(scene):
    from mathutils import Vector
    count=0
    contacts=[]
    for frame_name in ('Guide frame 39','Guide frame 168'):
        frame=scene.objects[frame_name]
        plates=[p for p in frame.children if p.name.startswith('Crown deck skin')]
        studs=[p for p in frame.children if p.name.startswith('Deck stud')]
        pins=[p for p in frame.children if p.name.startswith('Pinned expansion knuckle')]
        if (len(plates),len(studs),len(pins))!=(16,64,6):
            raise ValueError('An inspection cover or accessible expansion link is missing')
        for stud in studs:
            ray=Vector((stud.location.x,stud.location.y,1.25))
            for plate in plates:
                local=plate.matrix_basis.inverted()@ray
                found,position,_,_=plate.ray_cast(local,Vector((0,0,-1)),distance=.30)
                if found:
                    contacts.append(position.z-(stud.location.z-stud.dimensions.z/2))
                    break
            else:
                raise ValueError('A deck stud is outside its folded cover')
        count+=len(pins)
    if min(contacts)<.012 or max(contacts)>.028:
        raise ValueError('Check crown fastener seating and access')
    return {'seated_studs':len(contacts),'accessible_expansion_links':count,
            'min_stud_engagement_m':min(contacts),'max_stud_engagement_m':max(contacts)}


def physical_sets():
    scene=bpy.data.scenes['elevator']
    near=next(o for o in scene.objects if '84 km of surveyed relief' in o.name)
    far=next(o for o in scene.objects if o.name.startswith('Distant Alpine horizon'))
    if 'survey_perimeter_vertices' in near:
        edge=list(near['survey_perimeter_vertices'])
        if len(set(edge))!=len(edge) or min(edge)<0 or max(edge)>=len(near.data.vertices):
            raise ValueError('The refined survey has an invalid regional boundary')
    else:
        side=math.isqrt(len(near.data.vertices))
        if side*side!=len(near.data.vertices):
            raise ValueError('The original survey must have square sampling')
        last=side-1
        edge=[*range(side),*(y*side+last for y in range(1,side)),
              *(last*side+x for x in range(last-1,-1,-1)),*(y*side for y in range(last-1,0,-1))]
    seam=max(((near.matrix_world@near.data.vertices[i].co)-
              (far.matrix_world@far.data.vertices[j].co)).length for j,i in enumerate(edge))
    if len(edge)!=far['stitched_edge_vertices'] or seam>0.005:
        raise ValueError(f'Near and far terrain separate by {seam:.5f} m')
    files=set()
    for data in [*bpy.data.images,*bpy.data.volumes]:
        if getattr(data,'packed_file',None) or not data.filepath:
            continue
        path=Path(bpy.path.abspath(data.filepath,library=data.library))
        if not path.is_file():
            raise FileNotFoundError(f'{data.name}: {path}')
        files.add(path)
    clouds=[o for o in scene.objects if o.type=='VOLUME' and not o.hide_render]
    grids={}
    for volume in {o.data for o in clouds}:
        was_loaded=volume.grids.is_loaded
        volume.grids.load()
        try:
            grids[volume.name]=[grid.name for grid in volume.grids]
            if 'density' not in grids[volume.name]:
                raise ValueError(f'Cloud volume {volume.name} has no density field')
        finally:
            if not was_loaded:
                volume.grids.unload()
    ring=bpy.data.objects['Cassini rings · finite volume']
    tau=bpy.data.images['Voyager 2 UVS · normal optical depth']
    if not tau.packed_file or ring['physical_layer_thickness_m']<=0:
        raise ValueError('The Saturn ring needs its measured depth profile and a finite volume')
    ropes=[o for o in scene.objects if o.name.startswith('Main tension rope')]
    continuations=[o for o in scene.objects if o.name.startswith('Continuous tension line')]
    if not ropes or len(continuations)!=2*len(ropes):
        raise ValueError('Each wound cable must continue above and below the local guidework')
    # Certify the cast openings as actual bores. The plate is shared across
    # the six halls, and each rotor sits in the frame of its own hall.
    halls=[o for o in scene.objects if o.name.startswith('Heat-recovery intake hall')]
    ports_per_hall=[]
    releases_per_hall=[]
    graph=bpy.context.evaluated_depsgraph_get()
    for hall in halls:
        rotors=[o for o in hall.children if o.name.startswith('Forced-draft impeller')]
        ports_per_hall.append(len(rotors))
        vents=[o for o in hall.children if o.name.startswith('Open ground relief valve')]
        steam=[o for o in hall.children if o.name.startswith('Apron relief plume') and o.active_material]
        racks=[o for o in hall.children if o.name.startswith('Flanged pressure equalising line') and o.type=='CURVE']
        decks=[o for o in hall.children if o.name.startswith('Inclined maintenance grating') and o.type=='MESH']
        if (len(vents),len(steam),len(racks),len(decks))!=(2,2,6,32):
            raise ValueError(f'Incomplete blowdown vents, pipe rack or open decking in {hall.name}')
        releases_per_hall.append(len(steam))
        plate=next((o for o in hall.children if o.name.startswith('Machined inlet bulkhead')),None)
        if plate is None:
            continue  # The older castings have no separately machined plate.
        if len(rotors)!=4:
            raise ValueError('A revised recovery hall must have four rotor shafts')
        steel=BVHTree.FromObject(plate,graph)
        for rotor in rotors:
            origin=Vector((1.0,rotor.location.y,rotor.location.z))
            backward=Vector((-1,0,0))
            if (steel.ray_cast(origin,backward,2.0)[0] is not None or
                    steel.ray_cast(origin+Vector((0,0,1.65)),backward,2.0)[0] is None):
                raise ValueError('An inlet is blocked or the cast plate around the bore is absent')
    water=next(o for o in clouds if o.name.startswith('Valley cloud field'))
    recorded=json.loads((ROOT/'measurements/valley-cloud-source.json').read_text('utf8'))
    if (water.matrix_world.translation-Vector(recorded['centre_world_m'])).length>.01:
        raise ValueError('The loaded valley water differs from its surveyed terrain registration')
    bank=scene.objects['Cumulus · WDAS cumulus · half']
    if max(bank.scale)-min(bank.scale)>.0001:
        raise ValueError('The photographed cumulus tower has a distorted vertical aspect')
    return {'valley_water_centre_m':list(water.matrix_world.translation),
            'photographed_cumulus_scale':list(bank.scale),'guide_cover_contacts':guide_cover_contacts(scene),
            'regional_survey_mesh':regional_survey_mesh(far),
            'guide_fasteners':guide_fastener_contacts(scene),'guide_rollers':roller_contact(scene),
            'local_ground_faces':len(near.data.polygons),'far_ground_faces':len(far.data.polygons),
            'far_terrain_range_m':far['range_from_site_m'],'regional_elevation_tiles':far['regional_terrain_tiles'],
            'boundary_vertices':len(edge),'maximum_terrain_seam_m':seam,
            'vdb_cloud_instances':len(clouds),'vdb_grids':grids,'external_files_resolved':len(files),
            'wind_sheared_volumes':sum(o.name.startswith('Sheared cloud filament') for o in scene.objects),
            'extraction_plumes':sum(o.name.startswith('Extraction exhaust') for o in scene.objects),
            'apron_relief_plumes_per_hall':releases_per_hall,
            'intake_rotors_per_hall':ports_per_hall,
            'regional_atmosphere_width_m':bpy.data.objects['Atmospheric volume · curved regional troposphere'].dimensions.x,
            'wound_ropes':len(ropes),'continuous_remote_lengths':len(continuations),
            'road_faces':len(bpy.data.objects['Reactor service roads and wheel tracks'].data.polygons),
            'ring_layer_thickness_m':ring['physical_layer_thickness_m'],'ring_volume_faces':len(ring.data.polygons),
            'resolved_ring_bodies':bpy.data.objects['Resolved ring particles']['body_count'],
            'resolved_ring_extent_m':bpy.data.objects['Resolved ring particles']['resolved_extent_m'],
            'saturn_atmosphere_height_m':bpy.data.objects['Saturn · upper atmosphere']['top_above_cloud_deck_m']}


def run():
    out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    out.mkdir(parents=True,exist_ok=True)
    report={'courier':station_clearance(),'elevator':elevator_clearance()}
    report['elevator']['carriage_sightlines']=carriage_sightlines()
    report['physical_sets']=physical_sets()
    tracks,count=camera_check_and_directions()
    report['camera']={'checked_stereo_poses':count,'directions_per_eye':26,'clearance_radius_m':1.5,
                      'sample_spacing_seconds':0.5}
    for name,data in [('geometry.json',report),('directions.json',tracks)]:
        target=out/name
        temp=target.with_suffix('.partial.json')
        temp.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
        temp.replace(target)
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':
    run()
