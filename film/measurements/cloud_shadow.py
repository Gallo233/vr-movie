"""Measure one cloud's lighting contribution on the surveyed ground at 01:13."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np
import OpenImageIO as oiio


@dataclass
class Receiver:
    cloud: bpy.types.Object
    point: Vector
    incidence: float
    blocking_ridge_m: float | None


cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument('project', type=Path, help='The editable production .blend')
cli.add_argument('destination', type=Path, help='Directory for both exposures and the measurement')
cli.add_argument('receiver', choices=('apron','sunlit'), help='Plant apron or a directly sunlit slope')
args = cli.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
project = args.project.resolve()
destination = args.destination.resolve()
mode = args.receiver
destination.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(str(project), link=False, relative=False) as (source, subset):
    subset.objects = [name for name in source.objects if '84 km of surveyed relief' in name
                      or name.startswith(('Distant Alpine horizon','Low sun across steelwork', 'Atmospheric volume', 'Cumulus · WDAS cumulus · quarter'))]
    subset.worlds = [name for name in source.worlds if name.startswith('Alpine daylight')]
for obj in subset.objects:
    scene.collection.objects.link(obj)
if len(subset.worlds) != 1 or not any(o.name.startswith('Atmospheric volume') for o in subset.objects):
    raise ValueError('The regional air and daylight world are required for this measurement.')
scene.world = subset.worlds[0]
for resource in [*bpy.data.images, *bpy.data.volumes]:
    if resource.filepath and not getattr(resource, 'packed_file', None):
        asset = project.parent/'assets'/Path(resource.filepath).name
        if not asset.is_file():
            raise FileNotFoundError(asset)
        resource.filepath = str(asset)
scene.frame_set(73*90+1)
bpy.context.view_layer.update()
sun = next(o for o in subset.objects if o.type=='LIGHT')
sunward = (sun.matrix_world.to_quaternion() @ Vector((0,0,1))).normalized()
assert sunward.z > 0
sample_centre = Vector((-9.984,73.008,-42.64))
near_plant = Vector((4250,3950,-4170))
banks = [o for o in subset.objects if o.type=='VOLUME']
land = [o for o in subset.objects if 'surveyed relief' in o.name or o.name.startswith('Distant Alpine horizon')]
deps = bpy.context.evaluated_depsgraph_get()
trees = [(o.matrix_world.copy(),o.matrix_world.inverted(),BVHTree.FromObject(o,deps)) for o in land]

def ground_ray(origin, direction):
    hits = []
    for matrix, inverse, tree in trees:
        local_direction = (inverse.to_3x3() @ direction).normalized()
        point, normal, _, _ = tree.ray_cast(inverse @ origin, local_direction)
        if point is not None:
            position = matrix @ point
            world_normal = (inverse.to_3x3().transposed() @ normal).normalized()
            hits.append(((position-origin).length, position, world_normal))
    return min(hits, key=lambda hit: hit[0]) if hits else None


receivers = []
for obj in banks:
    centre = obj.matrix_world @ sample_centre
    if (centre-near_plant).length > 43000:
        continue
    ground = ground_ray(centre, -sunward)
    if ground is None:
        continue
    _, position, normal = ground
    blocker = ground_ray(position+normal, sunward)
    receivers.append(Receiver(obj, position, float(normal.dot(sunward)), blocker[0] if blocker else None))
if mode == 'apron':
    receiver = min(receivers, key=lambda r: (r.cloud.matrix_world @ sample_centre - near_plant).length)
else:
    # Select by actual direct illumination before measuring either image. Only
    # a separate VDB bank with an unoccluded Sun can cast an isolated direct shadow.
    lit = [r for r in receivers if r.blocking_ridge_m is None
           and r.incidence > 0.15 and r.cloud.scale.x*413.088 > 3000]
    if not lit:
        raise ValueError('No directly sunlit receiver was found')
    receiver = min(lit, key=lambda r: (r.point-near_plant).length)
bank = receiver.cloud
centre = bank.matrix_world @ sample_centre
del trees
for other in banks:
    if other != bank:
        bpy.data.objects.remove(other, do_unlink=True)
bank.data.grids.load()
assert 'density' in [grid.name for grid in bank.data.grids]
bank.visible_camera = False
assert bank.visible_shadow

cam = bpy.data.objects.new('Ground irradiance observer',bpy.data.cameras.new('Ground observer'))
scene.collection.objects.link(cam)
cam.location = receiver.point + Vector((0, 0, 4800))
cam.rotation_euler = (0,0,0)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 3900 if mode=='apron' else max(6200,bank.scale.x*413.088*1.85)
cam.data.clip_end = 100000
scene.camera = cam
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 40
scene.cycles.adaptive_min_samples = 8
scene.cycles.adaptive_threshold = 0.015
scene.cycles.max_bounces = scene.cycles.volume_bounces = 12
scene.cycles.use_denoising = False
scene.cycles.seed = 6107
scene.render.use_multiview = False
scene.render.resolution_x,scene.render.resolution_y = 384,256
scene.render.resolution_percentage = 100
scene.render.use_persistent_data = False
scene.view_settings.view_transform = 'AgX'
info = {}
luminance = []
for name,enabled in [('cloud-present',True),('cloud-removed',False)]:
    bank.hide_render = not enabled
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '16'
    scene.render.filepath = str(destination/(name+'.exr'))
    bpy.ops.render.render(write_still=True,scene=scene.name)
    rgb = oiio.ImageBuf(str(destination/(name+'.exr'))).get_pixels(oiio.FLOAT)[...,:3]
    if rgb.shape != (256,384,3) or not np.isfinite(rgb).all():
        raise ValueError('Incomplete ground measurement')
    signal = rgb @ np.array([0.2126,0.7152,0.0722])
    luminance.append(signal)
    info[name] = {'mean_linear_luminance':float(signal.mean())}
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_depth = '8'
    bpy.data.images['Render Result'].save_render(str(destination/(name+'.png')),scene=scene)
with_cloud,clear = luminance
# Average cells in linear light before taking ratios to reject path sampling noise.
tiles = [a.reshape(16,16,24,16).mean(axis=(1,3)) for a in (with_cloud,clear)]
attenuation = 1-tiles[0]/np.maximum(tiles[1],1e-7)
with project.open('rb') as f:
    identity = hashlib.file_digest(f,'sha256').hexdigest()
measurements = {
    'project_sha256': identity,
    'world_seconds': 73,
    'cloud': bank.name,
    'selection': mode,
    'density_asset': Path(bank.data.filepath).name,
    'cloud_center_m': list(centre),
    'sun_direction': list(sunward),
    'shadow_axis_on_terrain_m': list(receiver.point),
    'field_width_m': cam.data.ortho_scale,
    'sun_incidence_cosine': receiver.incidence,
    'terrain_blocking_sun_distance_m': receiver.blocking_ridge_m,
    'receiver': 'authored local and regional elevation meshes with original surface and air',
    'lighting': 'authored sun and daylight world with the selected cloud hidden from primary rays',
    'exposures': info,
    'tile_size_pixels': [16, 16],
    'tile_count': int(attenuation.size),
    'mean_ground_luminance_reduction': float(1-with_cloud.mean()/clear.mean()),
    'tiles_darker_by_over_10_percent': int((attenuation>0.10).sum()),
    '95th_percentile_tile_attenuation': float(np.quantile(attenuation, 0.95)),
}
(destination/'ground-shadow.json').write_text(json.dumps(measurements,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(measurements,ensure_ascii=False),flush=True)
