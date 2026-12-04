"""Measure the animated, saved liquid-water volume against its three source-time grids."""
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
import OpenImageIO as oiio
import openvdb as vdb


project,out=(Path(k).resolve() for k in sys.argv[sys.argv.index('--')+1:])
out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
with bpy.data.libraries.load(str(project),link=False,relative=False) as (src,got):
    got.objects=[o for o in src.objects if o.startswith('Valley cloud field · UCLA-LES')]
assert len(got.objects)==1
water=got.objects[0];scene.collection.objects.link(water)
field=project.parent/'assets'/Path(water.data.filepath).name
water.data.filepath=str(field)
source=json.loads((project.parent/'measurements/valley-cloud-source.json').read_text('utf8'))
assert source['sha256']==hashlib.sha256(field.read_bytes()).hexdigest()
world=water.matrix_basis.copy()
water.location=(0,0,0);water.rotation_euler=(0,0,0)
scene.render.engine='CYCLES';scene.render.use_multiview=False
scene.render.resolution_x=scene.render.resolution_y=256
scene.render.resolution_percentage=100
scene.cycles.device='CPU';scene.cycles.samples=192;scene.cycles.use_denoising=False
scene.cycles.use_adaptive_sampling=False;scene.cycles.volume_bounces=0
scene.cycles.max_bounces=2;scene.cycles.use_animated_seed=False;scene.cycles.seed=51
scene.cycles.volume_biased=True;scene.cycles.volume_max_steps=2048
scene.render.use_persistent_data=False
cam=bpy.data.cameras.new('Normal-incidence extinction meter')
cam.type='ORTHO';cam.ortho_scale=6400;cam.clip_end=8000
camera=bpy.data.objects.new(cam.name,cam);scene.collection.objects.link(camera)
camera.location=(0,0,3250);scene.camera=camera
mesh=bpy.data.meshes.new('Diffuse reference plane');mesh.from_pydata([(-3800,-3800,0),(3800,-3800,0),(3800,3800,0),(-3800,3800,0)],[],[(0,1,2,3)])
plane=bpy.data.objects.new('Unscattered reference beam',mesh);scene.collection.objects.link(plane)
light=bpy.data.materials.new('Camera-ray-only radiometer source');light.use_nodes=True
n=light.node_tree.nodes;n.clear()
path=n.new('ShaderNodeLightPath');emit=n.new('ShaderNodeEmission');end=n.new('ShaderNodeOutputMaterial')
light.node_tree.links.new(path.outputs['Is Camera Ray'],emit.inputs['Strength'])
light.node_tree.links.new(emit.outputs[0],end.inputs['Surface']);mesh.materials.append(light)
scene.view_settings.view_transform='Raw'
scene.render.image_settings.file_format='OPEN_EXR';scene.render.image_settings.color_depth='16'
scene.render.image_settings.color_mode='RGB';scene.render.image_settings.exr_codec='ZIP'
def expose(name):
    dest=out/(name+'.exr');scene.render.filepath=str(dest)
    bpy.ops.render.render(write_still=True)
    return oiio.ImageBuf(str(dest)).get_pixels(oiio.FLOAT)[:,:,0].astype(float)
water.hide_render=True
clear=expose('open-beam')
assert np.min(clear)>.998 and np.max(clear)<1.002
water.hide_render=False
depths=[]
for name in ('density','density_10s','density_20s'):
    grid=vdb.read(str(field),name)
    a=np.empty(source['voxel_grid_shape'],np.float32);grid.copyToArray(a)
    spacing=np.asarray(grid.transform.voxelSize())
    if a.shape[:2]!=(256,256) or not np.allclose(spacing,[25]*3):
        raise ValueError('The 25 m radiometer requires the original 256 by 256 simulation grid')
    depths.append(a.sum(axis=2,dtype=np.float64).T[::-1]*spacing[2])
def bin4(a):
    return a.reshape(64,4,64,4).mean(axis=(1,3))
observations=[];records=[]
for sec,i,w in [(72,0,0),(82,1,0),(90,1,.8)]:
    scene.frame_set(sec*90+1)
    measured=expose(f'cloud-water-{sec}s')/clear
    prediction=np.exp(-((1-w)*depths[i]+w*depths[i+1]))
    a,b=bin4(prediction),bin4(measured)
    if not np.isfinite(measured).all() or np.std(measured)<.12:
        raise ValueError('The rendered cloud field is missing its density grid')
    corr=float(np.corrcoef(a.ravel(),b.ravel())[0,1])
    record={'seconds':sec,'source_mixed_weight':w,'mean_measured_direct_transmission':float(measured.mean()),
            'mean_voxel_centre_prediction':float(prediction.mean()),'4x4_cell_correlation':corr,
            '4x4_mean_absolute_error':float(np.abs(a-b).mean())}
    observations.append(measured)
    records.append(record)
    print(record,flush=True)
    if corr<.85:raise ValueError('Check vertical orientation and signed volume attenuation')
observed_delta=bin4(observations[-1]-observations[0])
expected_delta=bin4(np.exp(-(.2*depths[1]+.8*depths[2]))-np.exp(-depths[0]))
time_corr=float(np.corrcoef(observed_delta.ravel(),expected_delta.ravel())[0,1])
if time_corr<.58:raise ValueError('The animated cloud does not follow the source changes')
record={'project':project.name,'project_sha256':hashlib.sha256(project.read_bytes()).hexdigest(),
        'volume_sha256':source['sha256'],'domain_m':6400,'pixel_size_m':6400/scene.render.resolution_x,'camera_samples':scene.cycles.samples,
        'records':records,'72_to_90s_change_correlation':time_corr,
        'mean_absolute_measured_transmission_change':float(np.abs(observations[-1]-observations[0]).mean())}
(out/'measurement.json').write_text(json.dumps(record,indent=2),encoding='utf8')
