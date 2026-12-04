"""Render independent camera positions and isolated physical passes for review."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
import OpenImageIO as oiio

sys.path.insert(0,str(Path(__file__).resolve().parent))
from render_frames import optix,cut_camera


def render(scene,cam,out,name):
    dst=out/(name+'.png')
    scene.camera=cam
    scene.render.filepath=str(dst)
    bpy.ops.render.render(write_still=True,scene=scene.name)
    if scene.camera!=cam or cam.data.type!='PERSP':
        raise ValueError('A shot marker replaced the independent inspection camera')
    print('INSPECTION',name,flush=True)


def landscape_motion(scene,cam,pose,out):
    """Photograph the frozen valley at 48 real camera positions along the measured baseline."""
    import hashlib
    import subprocess
    from production import find_tool
    with Path(bpy.data.filepath).open('rb') as source:
        project=hashlib.file_digest(source,'sha256').hexdigest()
    fps,count=24,48
    scene.frame_set(73*90+1)
    scene.render.resolution_x,scene.render.resolution_y=448,296
    scene.render.resolution_percentage=100
    scene.cycles.samples=16
    scene.cycles.adaptive_min_samples=4
    cam.data.lens=17.5
    cam.matrix_world=pose
    origin=pose.translation.copy()
    travel=Vector((405,175,96))
    frames=out/('valley-frames-'+project[:12])
    frames.mkdir(exist_ok=True,parents=True)
    positions=[]
    for i in range(count):
        t=i/(count-1)
        distance=t*t*(3-2*t)
        cam.location=origin+travel*distance
        bpy.context.view_layer.update()
        positions.append([float(x) for x in cam.matrix_world.translation])
        name=f'valley-{i:03d}'
        previous=frames/(name+'.png')
        if previous.exists():
            buf=oiio.ImageBuf(str(previous))
            if (buf.spec().width,buf.spec().height)==(448,296) and buf.read():
                continue
        render(scene,cam,frames,name)
    assert abs((Vector(positions[-1])-Vector(positions[0])).length-travel.length)<0.002
    video=out/'valley-camera-travel.mp4'
    temp=out/'valley-camera-travel.partial.mp4'
    subprocess.run([str(find_tool('ffmpeg')),'-hide_banner','-loglevel','error','-xerror','-y',
                    '-framerate',str(fps),'-i',str(frames/'valley-%03d.png'),'-frames:v',str(count),
                    '-c:v','libx264','-crf','14','-preset','fast','-pix_fmt','yuv420p',
                    '-movflags','+faststart','-an',str(temp)],check=True)
    probe=subprocess.check_output([str(find_tool('ffprobe')),'-v','error','-count_frames','-select_streams','v:0',
                                  '-show_entries','stream=nb_read_frames,avg_frame_rate','-of','json',str(temp)])
    stream=json.loads(probe)['streams'][0]
    if int(stream['nb_read_frames'])!=count or stream['avg_frame_rate']!='24/1':
        raise ValueError('Incomplete camera-travel inspection')
    temp.replace(video)
    (out/'valley-camera-travel.json').write_text(json.dumps({'project_sha256':project,'world_seconds':73,
        'fps':fps,'independently_rendered_views':count,'baseline_m':travel.length,
        'camera_world_positions_m':positions},indent=2),encoding='utf8')


def compare_intake_framing(scene,cam,out):
    reference=json.loads((Path(__file__).parent/'measurements/engine-intakes-reference.json').read_text(encoding='utf8'))
    halls=[o for o in scene.objects if o.name.startswith('Heat-recovery intake hall')]
    groups=[[o for o in hall.children if o.name.startswith('Forced-draft impeller')] for hall in halls]
    groups=[rotors for rotors in groups if len(rotors)==len(reference['shaft_centres_px'])]
    if not groups:
        return
    def distance(rotors):
        centre=sum((o.matrix_world.translation for o in rotors),Vector((0,0,0)))/len(rotors)
        return (centre-cam.matrix_world.translation).length
    width,height=reference['comparison_size_px']
    coords=[world_to_camera_view(scene,cam,o.matrix_world.translation) for o in min(groups,key=distance)]
    if any(p.z<=0 for p in coords):
        raise ValueError('A comparison shaft is behind the 01:28 camera')
    pixels=sorted([round(p.x*width,2),round((1-p.y)*height,2)] for p in coords)
    errors=[round(float(np.hypot(x-u,y-v)),2) for (x,y),(u,v) in zip(pixels,reference['shaft_centres_px'])]
    report={'production_second':88,'reference':reference,'projected_shaft_centres_px':pixels,
            'distance_from_marked_reference_px':errors}
    (out/'88-framing.json').write_text(json.dumps(report,indent=2),encoding='utf8')


def cloud_shadows(scene,cam,out,banks):
    # Hide the cloud from primary rays so both frames show exactly the same
    # ground. Secondary rays still traverse the cloud in the first frame.
    cam.location=(-1710,1510,11720)
    cam.rotation_euler=(Vector((-1350,1340,-4200))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=36
    scene.render.use_persistent_data=False
    for cloud in banks:
        cloud.visible_camera=False
    render(scene,cam,out,'08-ground-in-cloud-shadow')
    for cloud in banks:
        cloud.hide_render=True
    render(scene,cam,out,'09-ground-clear')
    luma=[]
    for name in ('08-ground-in-cloud-shadow','09-ground-clear'):
        rgb=oiio.ImageBuf(str(out/(name+'.png'))).get_pixels(oiio.FLOAT)[:,:,:3]
        luma.append(rgb@np.asarray([0.2126,0.7152,0.0722]))
    delta=luma[1]-luma[0]
    report={'camera_m':list(cam.location),'time_seconds':81,'vdb_instances':sum(o.type=='VOLUME' for o in banks),
            'wind_sheared_volumes':sum(o.name.startswith('Sheared cloud filament') for o in banks),
            'extraction_plumes':sum(o.name.startswith('Extraction exhaust') for o in banks),
            'mean_display_luma_with_cloud_lighting':float(luma[0].mean()),
            'mean_display_luma_clear':float(luma[1].mean()),
            'fraction_of_ground_darker_by_over_5_percent_of_display_range':float(np.mean(delta>0.05))}
    (out/'cloud-shadows.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


def cloud_motion(scene,cam,pose,clouds,width,height):
    banks=[o for o in clouds if o.type=='VOLUME']
    # Local density bounds travel with each bank. Lock the camera so the
    # measurement isolates the motion of the weather over the ground.
    centres=[sum((Vector(p) for p in o.bound_box),Vector((0,0,0)))/8 for o in banks]
    positions=[];screens=[]
    for second in (72,74):
        scene.frame_set(second*90+1);cam.matrix_world=pose
        bpy.context.view_layer.update()
        points=[o.matrix_world@p for o,p in zip(banks,centres)]
        positions.append(points)
        screens.append([world_to_camera_view(scene,cam,p) for p in points])
    shifts=[(b-a).length for a,b in zip(*positions)]
    visible=[np.hypot((b.x-a.x)*width,(b.y-a.y)*height) for a,b in zip(*screens)
             if all(0<p.x<1 and 0<p.y<1 and p.z>0 for p in (a,b))]
    scene.frame_set(73*90+1);cam.matrix_world=pose
    bpy.context.view_layer.update()
    return {'seconds':[72,74],'camera_locked':True,'tracked_density_bounds':len(banks),
            'median_travel_m':float(np.median(shifts)) if shifts else None,
            'centres_visible_to_camera':len(visible),'median_image_motion_px':float(np.median(visible)) if visible else None}


def landscape(scene,cam,pose,out,land,clouds,air):
    scene.frame_set(73*90+1);cam.matrix_world=pose;cam.data.lens=17.5
    bpy.context.view_layer.update()
    render(scene,cam,out,'01-valley')
    frame=cam.data.view_frame(scene=scene)
    left,right=min(v.x for v in frame),max(v.x for v in frame)
    bottom,top=min(v.y for v in frame),max(v.y for v in frame)
    dep=bpy.context.evaluated_depsgraph_get()
    terrain=[(o.matrix_world.copy(),o.matrix_world.inverted(),BVHTree.FromObject(o,dep)) for o in land]
    def first_ground(origin,direction):
        hits=[]
        for matrix,inverse,tree in terrain:
            point,_,_,_=tree.ray_cast(inverse@origin,(inverse.to_3x3()@direction).normalized())
            if point is not None:
                world=matrix@point
                hits.append(((world-origin).length,world))
        return min(hits,key=lambda pair:pair[0]) if hits else (None,None)
    samples=[]
    eye_a=cam.matrix_world.translation.copy()
    for u in np.linspace(0.07,0.93,17):
        for v in np.linspace(0.10,0.91,12):
            d=Vector((left+u*(right-left),bottom+v*(top-bottom),frame[0].z))
            dist,point=first_ground(eye_a,pose.to_quaternion()@d.normalized())
            if point is not None:
                samples.append((dist,point,world_to_camera_view(scene,cam,point)))
    cam.location+=Vector((405,175,96))
    bpy.context.view_layer.update()
    eye_b=cam.matrix_world.translation.copy()
    render(scene,cam,out,'02-valley-offset')
    width=scene.render.resolution_x*scene.render.resolution_percentage//100
    height=scene.render.resolution_y*scene.render.resolution_percentage//100
    bins={'under_15_km':[],'15_to_45_km':[],'over_45_km':[]}
    for dist,point,pixel_a in samples:
        pixel_b=world_to_camera_view(scene,cam,point)
        if not (0<pixel_b.x<1 and 0<pixel_b.y<1 and pixel_b.z>0):
            continue
        ray=point-eye_b
        nearest,_=first_ground(eye_b,ray.normalized())
        if nearest is None or abs(nearest-ray.length)>4:
            continue
        move=np.hypot(width*(pixel_b.x-pixel_a.x),height*(pixel_b.y-pixel_a.y))
        key='under_15_km' if dist<15000 else ('15_to_45_km' if dist<45000 else 'over_45_km')
        bins[key].append(float(move))
    report={'time_seconds':73,'camera_a_m':list(eye_a),'camera_b_m':list(eye_b),
            'baseline_m':(eye_b-eye_a).length,'image_pixels':[width,height],
            'ground_landmarks_visible_to_both_cameras':{
                k:{'count':len(v),'median_displacement_px':float(np.median(v)) if v else None} for k,v in bins.items()}}
    if sum(map(len,bins.values()))<15:
        raise ValueError('Too few shared terrain landmarks for a parallax measurement')
    cam.matrix_world=pose
    report['cloud_motion']=cloud_motion(scene,cam,pose,clouds,width,height)
    objects=[o for o in scene.objects if o.type in ('MESH','VOLUME','FONT','CURVE')]
    for light in (o for o in scene.objects if o.type=='LIGHT' and o.data.type!='SUN'):
        light.hide_render=True
    for obj in objects:
        obj.hide_render=obj not in land
    render(scene,cam,out,'03-valley-terrain')
    for obj in objects:
        obj.hide_render=obj not in clouds and obj!=air
    render(scene,cam,out,'04-valley-weather')
    (out/'landscape.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


def run():
    args=sys.argv[sys.argv.index('--')+1:]
    out=Path(args[0]).resolve()
    out.mkdir(parents=True,exist_ok=True)
    scene=bpy.data.scenes['elevator']
    bpy.context.window.scene=scene
    use_cpu='cpu' in args[1:]
    if use_cpu or optix()=='CPU':
        scene.cycles.device='CPU'
    scene.frame_set(73*90+1)
    cut_camera(scene,73*90+1)
    horizon_pose=scene.camera.matrix_world.copy()
    scene.frame_set(88*90+1)
    cut_camera(scene,88*90+1)
    detail_pose=scene.camera.matrix_world.copy()
    scene.frame_set(85*90+1)
    cut_camera(scene,85*90+1)
    engine_pose=scene.camera.matrix_world.copy()
    scene.frame_set(81*90+1)
    cut_camera(scene,81*90+1)
    hero=scene.camera
    # Rendering re-evaluates the frame and thus its editorial camera marker.
    # Temporarily unbind those markers in this diagnostic process only.
    for marker in scene.timeline_markers:
        if marker.camera:
            marker.camera=None
    cam=bpy.data.objects.new('Inspection · perspective camera',bpy.data.cameras.new('Rectilinear inspection'))
    scene.collection.objects.link(cam)
    cam.matrix_world=hero.matrix_world.copy()
    cam.data.clip_end=700000
    cam.data.lens=17.5
    scene.render.resolution_x,scene.render.resolution_y=1120,740
    scene.render.resolution_percentage=100
    scene.render.use_multiview=False
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.cycles.samples=48
    scene.cycles.adaptive_min_samples=8
    scene.cycles.denoising_use_gpu=not use_cpu
    original=cam.matrix_world.copy()
    if 'fast' in args[1:]:
        scene.render.resolution_percentage=72
        scene.cycles.samples=18
        scene.cycles.adaptive_min_samples=4
    if 'landscape-motion' in args[1:]:
        landscape_motion(scene,cam,horizon_pose,out)
        return
    if 'editorial' in args[1:]:
        selected={int(x) for x in args[1:] if x.isdecimal()}
        for second,pose,lens,label in ((73,horizon_pose,17.5,'valley'),(81,original,17.5,'shaft'),
                                      (85,engine_pose,20,'tower'),(88,detail_pose,24,'intakes')):
            if selected and second not in selected:
                continue
            scene.frame_set(second*90+1)
            cam.matrix_world=pose;cam.data.lens=lens
            render(scene,cam,out,f'{second}-{label}')
            if second==88:
                compare_intake_framing(scene,cam,out)
        return
    terrain=next(o for o in scene.objects if '84 km of surveyed relief' in o.name)
    distant=next(o for o in scene.objects if o.name.startswith('Distant Alpine horizon'))
    banks=[o for o in scene.objects if o.type=='VOLUME' or o.name.startswith(('Sheared cloud filament','Extraction exhaust','Apron relief plume'))]
    if 'shadows' in args[1:]:
        cloud_shadows(scene,cam,out,banks)
        return
    atmosphere=next(o for o in scene.objects if o.name.startswith('Atmospheric volume'))
    if 'landscape' in args[1:]:
        landscape(scene,cam,horizon_pose,out,(terrain,distant),banks,atmosphere)
        return
    report={'time_seconds':81,'main_camera_m':list(cam.location),'terrain_vertices':len(terrain.data.vertices),
            'terrain_quads':len(terrain.data.polygons),'source_range_m':list(terrain['source_elevation_range_m']),
            'horizon_range_m':distant['range_from_site_m'],'horizon_quads':len(distant.data.polygons),
            'cloud_volumes':len(banks),'cloud_fields':{}}
    for volume in (bpy.data.volumes['WDAS cumulus · half'],bpy.data.volumes['WDAS cumulus · quarter']):
        volume.grids.load()
        report['cloud_fields'][volume.name]=[g.name for g in volume.grids]
        if 'density' not in report['cloud_fields'][volume.name]:
            raise ValueError('Missing VDB density field')
    render(scene,cam,out,'01-camera')
    cam.location+=Vector((405,175,96))
    report['second_camera_m']=list(cam.location)
    report['baseline_m']=(cam.location-original.translation).length
    render(scene,cam,out,'02-offset')
    samples=[oiio.ImageBuf(str(out/(name+'.png'))).get_pixels(oiio.FLOAT)[::8,::8,:3]
             for name in ('01-camera','02-offset')]
    report['offset_view_mean_rgb_difference']=float(np.abs(samples[0]-samples[1]).mean())
    if report['offset_view_mean_rgb_difference']<0.015:
        raise ValueError('The two camera positions unexpectedly produced the same view')
    cam.matrix_world=original
    objects=[o for o in scene.objects if o.type in ('MESH','VOLUME','FONT','CURVE')]
    for obj in objects:
        obj.hide_render=obj not in (terrain,distant)
    render(scene,cam,out,'03-terrain')
    for obj in objects:
        obj.hide_render=obj not in banks and obj!=atmosphere
    render(scene,cam,out,'04-clouds')
    for obj in objects:
        obj.hide_render=False
    centre=bpy.data.objects['Planetary Engine · ground installation'].matrix_world.translation
    cam.location=centre+Vector((-2300,-3150,1850))
    cam.rotation_euler=(centre+Vector((0,-350,1100))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=26
    render(scene,cam,out,'05-engine')
    hill=centre+Vector((-5750,-10200,2700))
    cam.location=hill
    cam.rotation_euler=(centre+Vector((2600,18500,2650))-hill).to_track_quat('-Z','Y').to_euler()
    cam.data.lens=32
    render(scene,cam,out,'06-valley-horizon')
    scene.frame_set(85*90+1)
    cam.matrix_world=engine_pose
    cam.data.lens=20
    render(scene,cam,out,'07-production-engine')
    (out/'physical-sets.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')


if __name__=='__main__':
    run()
