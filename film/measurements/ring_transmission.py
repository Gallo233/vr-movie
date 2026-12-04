"""Measure direct transmission through the saved ring geometry against Voyager 2 UVS."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
import numpy as np
import OpenImageIO as oiio


RADIAL_RANGE = (74000, 140750)
ENCKE_RANGE = (132850, 134350)
WIDTH, HEIGHT = 1536, 32


def bin_centres(bounds, count):
    inner, outer = bounds
    return inner + (np.arange(count) + 0.5) * (outer - inner) / count


def load_layer(project):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    with bpy.data.libraries.load(str(project), link=False, relative=False) as (_, selected):
        selected.objects = ['Cassini rings · finite volume', 'Saturn and its rings',
                            'A-ring encounter · physical metres']
    if any(obj is None for obj in selected.objects):
        raise ValueError('The saved ring volume and its coordinate systems are required.')
    for obj in selected.objects:
        scene.collection.objects.link(obj)
    for image in bpy.data.images:
        if image.filepath and not image.packed_file:
            path = project.parent / 'assets' / Path(image.filepath).name
            if not path.is_file():
                raise FileNotFoundError(path)
            image.filepath = str(path)
    scene.frame_set(105 * 90 + 1)
    bpy.context.view_layer.update()
    return scene, scene.objects['Cassini rings · finite volume']


def read_optical_depth(layer, raw, valid):
    nodes = layer.active_material.node_tree.nodes
    texture = next(n for n in nodes if n.label.startswith('Voyager 2 delta Sco'))
    image = texture.image
    if not (texture.outputs['Color'].is_linked and image.packed_file and image.colorspace_settings.name == 'Non-Color'):
        raise ValueError('Expected the connected linear optical-depth field embedded in the material.')
    width, height = image.size
    if (width, height) != (12288, 2):
        raise ValueError(f'Unexpected optical-depth field size {width} × {height}')
    pixels = np.empty(width * height * 4, np.float32)
    image.pixels.foreach_get(pixels)
    tau = pixels.reshape(height, width, 4)[0, :, 0].astype(float) * 6
    radii = bin_centres(RADIAL_RANGE, width)
    # Reproduce the three-sample registration filter from the source measurement.
    valid_tau = np.clip(raw[valid, 3], 0, 6)
    registered = np.convolve(np.interp(raw[:, 0], raw[valid, 0], valid_tau), [.2, .6, .2], mode='same')
    observed = radii <= raw[-1, 0]
    error = np.max(np.abs(tau[observed] - np.interp(radii[observed], raw[:, 0], registered)))
    if not np.isfinite(tau).all() or error > 1e-4:
        raise ValueError(f'Packed normal optical depth differs from registered data by {error}')
    return radii, tau, float(error)


def setup_backlight(scene):
    # A ray scattered by a particle sees black. Direct camera rays see unit white light.
    world = bpy.data.worlds.new('Unscattered backlight')
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    paths = tree.nodes.new('ShaderNodeLightPath')
    background = tree.nodes.new('ShaderNodeBackground')
    background.inputs['Color'].default_value = (1, 1, 1, 1)
    tree.links.new(paths.outputs['Is Camera Ray'], background.inputs['Strength'])
    tree.links.new(background.outputs[0], tree.nodes.new('ShaderNodeOutputWorld').inputs['Surface'])
    scene.world = world
    camera = bpy.data.objects.new('Transmission observer', bpy.data.cameras.new('Orthographic radial cut'))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.clip_end = 500000
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 96
    scene.cycles.use_adaptive_sampling = scene.cycles.use_denoising = False
    scene.cycles.volume_biased = True
    scene.cycles.volume_max_steps = 4096
    scene.cycles.volume_bounces = 4
    scene.cycles.seed = 6107
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.use_multiview = False
    scene.render.use_persistent_data = True
    fmt = scene.render.image_settings
    fmt.file_format, fmt.color_mode, fmt.color_depth = 'OPEN_EXR', 'RGB', '16'


def expose(scene, layer, path, bounds, elevation, present=True):
    parent = layer.parent.matrix_world
    ring_scale = 44.7 / 60268  # Planet-coordinate units per kilometre of ring radius.
    centre = parent @ Vector((np.mean(bounds) * ring_scale, 0, 0))
    rotation = parent.to_quaternion()
    radial = rotation @ Vector((1, 0, 0))
    tangent = rotation @ Vector((0, 1, 0))
    normal = rotation @ Vector((0, 0, 1))
    angle = math.radians(elevation)
    away = (normal * math.sin(angle) + tangent * math.cos(angle)).normalized()
    camera = scene.camera
    camera.rotation_euler = Matrix((radial, away.cross(radial).normalized(), away)).transposed().to_euler()
    camera.location = centre + away * 10000
    camera.data.ortho_scale = (bounds[1] - bounds[0]) * ring_scale * parent.to_scale().x
    layer.hide_render = not present
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    rgb = oiio.ImageBuf(str(path)).get_pixels(oiio.FLOAT)
    if rgb.shape != (HEIGHT, WIDTH, 3) or not np.isfinite(rgb).all():
        raise ValueError(f'Incomplete exposure {path}')
    return rgb.mean(axis=(0, 2))


def gap_edges(radius, transmission):
    indices = np.flatnonzero((radius > 133330) & (radius < 133830) & (transmission > .88))
    if not indices.size:
        raise ValueError('The Encke gap was absent at 88% transmission.')
    runs = np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1)
    largest = max(runs, key=len)
    return [float(radius[largest[0]]), float(radius[largest[-1]])]


def measure(project, out):
    out.mkdir(exist_ok=True, parents=True)
    raw = np.loadtxt(Path(__file__).with_name('voyager2-saturn-5km.tab'), delimiter=',')
    valid = raw[:, 1] > 0
    observed_transmission = np.where(valid, np.exp(-np.clip(raw[:, 3], 0, 6)), np.nan)
    scene, layer = load_layer(project)
    radii, tau, registration_error = read_optical_depth(layer, raw, valid)
    setup_backlight(scene)
    clear = expose(scene, layer, out/'00-open-reference.exr', RADIAL_RANGE, 90, False)
    if clear.min() < .985 or clear.max() > 1.015:
        raise ValueError('The unobstructed reference differs from unit radiance.')
    face = expose(scene, layer, out/'01-normal-incidence.exr', RADIAL_RANGE, 90) / clear
    grazing = expose(scene, layer, out/'02-thirty-degrees-above-plane.exr', RADIAL_RANGE, 30) / clear
    encke = expose(scene, layer, out/'03-encke-close.exr', ENCKE_RANGE, 90) / clear
    rays = bin_centres(RADIAL_RANGE, WIDTH)
    encke_r = bin_centres(ENCKE_RANGE, WIDTH)
    bands = {}
    for name, (low, high) in {'C': (74658, 92000), 'B': (92000, 117580),
                              'Cassini division': (117580, 122170), 'A': (122170, 136775)}.items():
        rendered = (rays >= low) & (rays < high)
        observed = (raw[:, 0] >= low) & (raw[:, 0] < high) & valid
        bands[name] = {'radius_km': [low, high],
                       'original_mean_normal_transmission': float(observed_transmission[observed].mean()),
                       'rendered_normal_transmission': float(face[rendered].mean()),
                       'rendered_at_30_deg_above_plane': float(grazing[rendered].mean())}
    source_edges = gap_edges(raw[:, 0], observed_transmission)
    render_edges = gap_edges(encke_r, encke)
    grid_km = float(np.median(np.diff(raw[:, 0])))
    with project.open('rb') as stream:
        signature = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = {'project_sha256': signature, 'layer': layer.name,
              'thickness_m': layer['physical_layer_thickness_m'], 'source_radius_km': [raw[0, 0], raw[-1, 0]],
              'source_samples': len(raw), 'source_grid_km': grid_km, 'packed_profile_bins': len(tau),
              'packed_max_abs_error_vs_registered_tau': registration_error,
              'backlight_range': [float(clear.min()), float(clear.max())], 'bands': bands,
              'encke_at_88_percent_transmission_km': {'original': source_edges, 'ray_traced': render_edges},
              'measurement': 'Unscattered backlight across the original seven-metre material at a radial cut away from the close ice patch.'}
    np.savez_compressed(out/'radial-readback.npz', radius=rays, face=face, grazing=grazing,
                        encke_radius=encke_r, encke=encke, packed_radius=radii, packed_tau=tau)
    (out/'transmission.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
    if max(abs(a-b) for a, b in zip(source_edges, render_edges)) > grid_km:
        raise ValueError('Measured Encke gap boundaries differ by more than one source radial sample.')
    if any(item['rendered_at_30_deg_above_plane'] >= item['rendered_normal_transmission'] for item in bands.values()):
        raise ValueError('The slanted ray should transmit less direct light in each measured band.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    measure(args.project.resolve(), args.output.resolve())
