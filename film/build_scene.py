"""Run inside Blender. Build all six editable sets in one portable project."""
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from geometry import Set, RAD, animate
from materials import palette
from station import build_station
from elevator import build_elevator,engine_camera
from celestial import build_rings,build_horizon,build_monolith,station_environment,ring_camera
from lensing import make_maps


def camera(s,scene,shot):
    camera_data=bpy.data.cameras.new('VR180 sphere · 64 mm')
    camera_data.type='PANO'
    camera_data.panorama_type='EQUIRECTANGULAR'
    camera_data.longitude_min,camera_data.longitude_max=RAD(-90),RAD(90)
    camera_data.latitude_min,camera_data.latitude_max=RAD(-90),RAD(90)
    camera_data.stereo.interocular_distance=0.064
    camera_data.stereo.convergence_mode='PARALLEL'
    camera_data.stereo.use_spherical_stereo=True
    camera_data.stereo.use_pole_merge=True
    camera_data.clip_start,camera_data.clip_end=0.05,9000000
    cam=s.obj('Audience · '+shot['title'],camera_data)
    move={
        'dawn':((1.2,-11,1.7),(-0.6,-7.4,2.05),4,0),
        'flyby':((8.6,1.0,2.0),(12.1,3.1,2.08),4,10),
        'elevator':((-3.10,11.91,90.96),(-2.90,12.09,91.04),-46,-3),
        'rings':((-0.6,-8,1),(-0.2,-3.0,1.16),1,-2),
        'horizon':((0,0,0),(0,0,0),3,-2),
        'monolith':((0,0,2.0),(0,0.7,2.0),1,0)
    }
    a,b,pitch,yaw=move[shot['id']]
    cam.rotation_euler=(RAD(90+pitch),0,RAD(yaw))
    if shot['id']=='flyby':
        a=Vector((27.20,55.42,13.02))
        b=Vector((27.59,55.78,13.06))
        target=Vector((26.64,60.59,12.40))
        cam.rotation_euler=(target-(a+b)*0.5).to_track_quat('-Z','Y').to_euler()
    animate(cam,'location',[(shot['start'],a),(shot['end'],b)])
    scene.camera=cam
    return cam


def settings(scene,shot):
    scene.render.engine='CYCLES'
    scene.cycles.device='GPU'
    scene.cycles.samples=80
    scene.cycles.adaptive_threshold=0.023
    scene.cycles.adaptive_min_samples=8
    scene.cycles.use_denoising=True
    scene.cycles.denoiser='OPENIMAGEDENOISE'
    scene.cycles.use_animated_seed=False
    scene.cycles.seed=6107
    scene.cycles.max_bounces=8
    scene.cycles.diffuse_bounces=3
    scene.cycles.glossy_bounces=3
    scene.cycles.transmission_bounces=4
    scene.cycles.transparent_max_bounces=8
    scene.cycles.volume_bounces=2
    if shot['id'] in ('dawn','flyby','rings','monolith'):
        # The thin planetary shell needs explicit sampling along each ray.
        # A planet-sized null-scattering majorant loses narrow cloud columns.
        scene.cycles.volume_biased=True
        scene.cycles.volume_max_steps=4096
        scene.cycles.volume_bounces=4
    scene.cycles.sample_clamp_indirect=5
    scene.render.fps=90
    scene.render.resolution_x=scene.render.resolution_y=4096
    scene.render.resolution_percentage=100
    scene.render.use_multiview=True
    scene.render.views_format='STEREO_3D'
    scene.render.image_settings.file_format='OPEN_EXR'
    scene.render.image_settings.color_depth='16'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.exr_codec='ZIP'
    scene.render.image_settings.views_format='INDIVIDUAL'
    scene.render.use_persistent_data=True
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.unit_settings.system='METRIC'
    scene.frame_start=shot['start']*90+1
    scene.frame_end=shot['end']*90
    scene.timeline_markers.new(shot['title'],frame=scene.frame_start)
    scene['start_seconds']=shot['start']
    scene['end_seconds']=shot['end']
    scene['shot_id']=shot['id']


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make_maps()
    spec=json.loads((ROOT/'timeline.json').read_text(encoding='utf-8'))
    m=palette()
    station=bpy.data.collections.new('Asterion · shared orbital assembly')
    build_station(station,m)
    all_scenes=[]
    for i,shot in enumerate(spec['shots']):
        scene=bpy.context.scene if i==0 else bpy.data.scenes.new(shot['id'])
        scene.name=shot['id']
        settings(scene,shot)
        collection=bpy.data.collections.new(shot['title']+' · set')
        scene.collection.children.link(collection)
        s=Set(collection)
        if shot['id'] in ('dawn','flyby'):
            scene.collection.children.link(station)
            station_environment(scene,s)
        elif shot['id']=='elevator':
            build_elevator(scene,s,m)
        elif shot['id']=='rings':
            build_rings(scene,s,m)
        elif shot['id']=='horizon':
            build_horizon(scene)
        else:
            build_monolith(scene,s,m)
        shot_camera=camera(s,scene,shot)
        if shot['id']=='rings':
            ring_camera(scene,s,shot_camera)
        elif shot['id']=='elevator':
            engine_camera(scene,s,shot_camera,shot['cuts'])
        scene.frame_set(scene.frame_start)
        all_scenes.append(scene)
    bpy.context.window.scene=all_scenes[0]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.clip_end=12000
                area.spaces.active.overlay.show_overlays=False
    for img in bpy.data.images:
        if img.source=='FILE' and img.filepath and not img.packed_file:
            img.filepath='//assets/'+Path(img.filepath).name
    for volume in bpy.data.volumes:
        if volume.filepath:
            volume.filepath='//assets/'+Path(volume.filepath).name
    # Save next to the final destination, preserving image-relative paths.
    tmp=ROOT/'CosmicOdyssey.partial.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp),relative_remap=False,compress=True)
    tmp.replace(ROOT/'CosmicOdyssey.blend')
    from scene_versions import record_build
    record_build(ROOT/'CosmicOdyssey.blend',bpy.app.version_string)
    print('Saved six sets,',len(bpy.data.objects),'editable objects.',flush=True)


if __name__=='__main__':
    build()
