"""Render the same horizon band either side of an in-place measured terrain refinement."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np
import OpenImageIO as oiio

project, out = (Path(path).resolve() for path in sys.argv[sys.argv.index('--')+1:])
out.mkdir(exist_ok=True,parents=True)
sys.path.insert(0,str(project.parent))
from geometry import Set
from terrain import distant_relief, local_surface

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(str(project),link=False,relative=False) as (src,got):
    got.objects = [name for name in src.objects if '84 km of surveyed relief' in name or name.startswith(('Distant Alpine horizon','Audience · alpine weather front','Atmospheric volume','Low sun across steelwork'))]
    got.worlds = [name for name in src.worlds if name.startswith('Alpine daylight')]
for obj in got.objects:
    scene.collection.objects.link(obj)
for asset in bpy.data.images:
    if asset.filepath and not asset.packed_file:
        path = project.parent/'assets'/Path(asset.filepath).name
        if not path.is_file(): raise FileNotFoundError(path)
        asset.filepath = str(path)
scene.world = got.worlds[0]
grid = next(obj for obj in got.objects if obj.name.startswith('Distant Alpine'))
rig = next(obj for obj in got.objects if obj.type=='CAMERA')
scene.frame_set(73*90+1)
cam = bpy.data.cameras.new('Regional ridgeline comparison')
eye = bpy.data.objects.new(cam.name,cam)
scene.collection.objects.link(eye)
eye.matrix_world = rig.matrix_world.copy()
cam.lens = 27; cam.clip_start = .05; cam.clip_end = 700000
scene.camera = eye
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 48; scene.cycles.use_adaptive_sampling = False
scene.cycles.seed = 6107; scene.cycles.denoising_use_gpu = False; scene.cycles.use_denoising = True
scene.cycles.volume_bounces = 8; scene.cycles.max_bounces = 10
scene.render.use_multiview = False; scene.render.use_persistent_data = False
scene.view_settings.view_transform = 'AgX'
w,h = 1408,896
rect = [0,160,w,324]
scene.render.resolution_x,scene.render.resolution_y = w,h
scene.render.resolution_percentage = 100
scene.render.use_border = scene.render.use_crop_to_border = True
scene.render.border_min_x, scene.render.border_max_x = 0,1
scene.render.border_min_y, scene.render.border_max_y = (h-rect[3])/h, (h-rect[1])/h
scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGB'; scene.render.image_settings.color_depth = '16'

def survey_rays():
    # Sample both the air/ground boundary and the actual first visible earth,
    # excluding the atmospheric domain hull from these geometric probes.
    rigid = eye.matrix_world.to_quaternion(); origin = eye.matrix_world.translation
    deps = bpy.context.evaluated_depsgraph_get()
    near = next(q for q in got.objects if '84 km of surveyed relief' in q.name)
    trees = [(ob.evaluated_get(deps),ob==grid) for ob in (near,grid)]
    distances = np.zeros((82,176))
    for j,py in enumerate(range(160,324,2)):
        for k,px in enumerate(range(4,w,8)):
            local = Vector((((px+.5)/w-.5)*36/27,(.5-(py+.5)/h)*36/27*h/w,-1)).normalized()
            direction = rigid@local
            hits = []
            for obj,far in trees:
                hit,loc,_,_ = obj.ray_cast(origin,direction,distance=700000)
                if hit:
                    hits.append(((loc-origin).length,far))
            if hits:
                nearest,far = min(hits)
                distances[j,k] = nearest if far else -nearest
    return distances

def photograph(name):
    final = out/(name+'.png')
    temp = out/(name+'.partial.png')
    scene.render.filepath = str(temp)
    bpy.ops.render.render(write_still=True)
    image = oiio.ImageBuf(str(temp)); px = image.get_pixels(oiio.FLOAT)
    if px.shape != (164,1408,3) or not np.isfinite(px).all() or np.std(px)<.012:
        raise ValueError(f'Incomplete {name} exposure {px.shape}')
    temp.replace(final)

if 'regional_survey' not in grid:
    raise ValueError('The saved scene has no refined regional mountain band')
refined_mesh = grid.data
near = next(obj for obj in got.objects if '84 km of surveyed relief' in obj.name)
axis, height, _ = local_surface()
coarse_object = distant_relief(Set(scene.collection),near,axis,height)
coarse_mesh = coarse_object.data
grid.data = coarse_mesh
bpy.data.objects.remove(coarse_object,do_unlink=True)
bpy.context.view_layer.update()
before = survey_rays()
photograph('regional-before')
grid.data = refined_mesh
bpy.data.meshes.remove(coarse_mesh)
bpy.context.view_layer.update()
after = survey_rays()
photograph('regional-after')
common = (before>0)&(after>0)
changed = common & (abs(before-after)>10)
if np.count_nonzero(changed)<100:
    raise ValueError('Few sightlines reached the new survey')
skyline = []
for col in range(before.shape[1]):
    a,b = np.flatnonzero(before[:,col]),np.flatnonzero(after[:,col])
    if len(a) and len(b): skyline.append(2*(int(a[0])-int(b[0])))
np.savez_compressed(out/'ray-depths.npz',before_m=before,after_m=after)
with project.open('rb') as handle:
    project_sha=hashlib.file_digest(handle,'sha256').hexdigest()
report = dict(camera=rig.name, time_s=73, eye_m=list(eye.location), lens_mm=cam.lens,
              size=[w,h], source_window=rect, samples=48, project_sha256=project_sha,
              actual_far_faces=len(grid.data.polygons), new_survey_vertices=grid['regional_survey_vertices'],
              radial_spacing_m=grid['regional_north_spacing_m'], previous_radial_spacing_m=list(grid['previous_radial_spacing_m']),
              region_height_change_quantiles_m=list(grid['regional_elevation_change_abs_percentiles_m']),
              matching_far_hits=int(common.sum()), changed_far_hits=int(changed.sum()),
              changed_depth_delta_quantiles_m=np.percentile(abs(before[changed]-after[changed]),[10,50,90,100]).tolist(),
              skyline_changed_columns=sum(v!=0 for v in skyline), skyline_signed_delta_extent_px=[min(skyline),max(skyline)],
              included=[o.name for o in got.objects])
(out/'regional-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
print('Regional survey check:',report['new_survey_vertices'],report['changed_far_hits'],report['skyline_changed_columns'],flush=True)
