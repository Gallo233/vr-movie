"""Blender worker. Each output index is sampled on the original 90 Hz timeline."""
import argparse
from pathlib import Path
import sys
import time

import bpy
import OpenImageIO as oiio


def cut_camera(scene,frame):
    cuts=[m for m in scene.timeline_markers if m.camera and m.frame<=frame]
    if cuts:
        scene.camera=max(cuts,key=lambda m:m.frame).camera


def readable_frame(path,width,height):
    if not path.is_file():
        return False
    handle=oiio.ImageInput.open(str(path))
    if not handle:
        return False
    try:
        spec=handle.spec()
        if (spec.width,spec.height)!=(width,height) or spec.nchannels<3:
            return False
        return handle.read_scanlines(height-1,height,0,0,3,oiio.FLOAT) is not None
    finally:
        handle.close()


def optix():
    prefs=bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX','CUDA','HIP','METAL','ONEAPI'):
        try:
            prefs.compute_device_type=backend
            prefs.get_devices()
        except (TypeError,RuntimeError):
            continue
        found=[d for d in prefs.devices if d.type==backend]
        if found:
            for device in prefs.devices:
                device.use=device.type==backend
            return backend+' / '+found[0].name
    return 'CPU'


def render(scene_name,index,fps,eye,samples,out,proof=False):
    out=out.resolve()
    scene=bpy.data.scenes[scene_name]
    bpy.context.window.scene=scene
    native=index*90/fps
    scene.frame_set(1+int(native),subframe=native-int(native))
    cut_camera(scene,1+native)
    scene.render.resolution_x=scene.render.resolution_y=eye
    scene.cycles.samples=samples
    scene.cycles.adaptive_min_samples=min(8,samples)
    if scene_name=='horizon':
        # Directional ray-transfer atlas has no noisy indirect-light integral.
        scene.cycles.samples=min(samples,8)
        scene.cycles.adaptive_min_samples=min(scene.cycles.samples,4)
        scene.cycles.use_denoising=False
    elif proof:
        scene.cycles.use_denoising=True
    scene.cycles.denoising_use_gpu=True
    fmt=scene.render.image_settings
    fmt.file_format='PNG' if proof else 'OPEN_EXR'
    fmt.color_mode='RGB'
    fmt.color_depth='8' if proof else '16'
    fmt.views_format='STEREO_3D' if proof else 'INDIVIDUAL'
    if proof:
        fmt.stereo_3d_format.display_mode='SIDEBYSIDE'
        fmt.stereo_3d_format.use_squeezed_frame=False
        fmt.compression=12
    out.mkdir(parents=True,exist_ok=True)
    stem=f'{scene_name}-{index:06d}'
    suffix='.png' if proof else '.exr'
    path=out/(stem+'.partial'+suffix)
    views=[''] if proof else ['_L','_R']
    outputs=[out/(stem+v+suffix) for v in views]
    if all(readable_frame(p,eye*(2 if proof else 1),eye) for p in outputs):
        return
    scene.render.filepath=str(path)
    start=time.monotonic()
    bpy.ops.render.render(write_still=True,scene=scene.name)
    for v,final in zip(views,outputs):
        src=out/(stem+'.partial'+v+suffix)
        if not src.is_file():
            raise RuntimeError('Missing rendered view '+str(src))
        src.replace(final)
    print(f'FRAME {scene_name} {index} {eye}px/eye {time.monotonic()-start:.2f}s',flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--shot')
    parser.add_argument('--first',type=int,default=0)
    parser.add_argument('--stop',type=int,default=1)
    parser.add_argument('--fps',type=int,default=90)
    parser.add_argument('--eye',type=int,default=4096)
    parser.add_argument('--samples',type=int,default=80)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--proof',action='store_true')
    parser.add_argument('--boards',action='store_true')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.shot and not args.boards:
        # A worker renders only one chapter. Keep shared station collections
        # that the active chapter references and free data used solely by the
        # other sets. The editable project on disk keeps all six chapters.
        current=bpy.data.scenes[args.shot]
        bpy.context.window.scene=current
        for unused in list(bpy.data.scenes):
            if unused!=current:
                bpy.data.scenes.remove(unused)
        bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    device=optix()
    if device=='CPU':
        for scene in bpy.data.scenes:
            scene.cycles.device='CPU'
    print('Cycles device',device,flush=True)
    if args.boards:
        for name,t in [('dawn',14),('flyby',37),('elevator',85),('rings',105),('horizon',141),('monolith',187)]:
            render(name,t*90,90,args.eye,args.samples,args.out,True)
    else:
        for i in range(args.first,args.stop):
            render(args.shot,i,args.fps,args.eye,args.samples,args.out,args.proof)


if __name__=='__main__':
    main()
