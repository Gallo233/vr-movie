"""Pack actual left/right scene-linear EXRs into display-referred 10-bit HEVC."""
import argparse
from pathlib import Path
import subprocess

import numpy as np
import OpenImageIO as oiio
import PyOpenColorIO as ocio


def read_eye(path, size, processor):
    source = oiio.ImageInput.open(str(path))
    if source is None:
        raise ValueError(f'{path}: {oiio.geterror()}')
    try:
        spec = source.spec()
        if (spec.width, spec.height) != (size, size) or spec.nchannels < 3:
            raise ValueError(f'Unexpected eye dimensions or channels in {path}')
        pixels = source.read_image(0, 0, 0, 3, oiio.FLOAT)
        if pixels is None:
            raise ValueError(f'{path}: {source.geterror()}')
    finally:
        source.close()
    pixels = np.ascontiguousarray(pixels, dtype=np.float32)
    processor.applyRGB(pixels)
    np.clip(pixels, 0, 1, out=pixels)
    np.multiply(pixels, 65535, out=pixels)
    return np.rint(pixels, out=pixels).astype('<u2')


def encode(args):
    config = ocio.Config.CreateFromFile(str(args.ocio))
    display='sRGB' if args.still else 'Rec.1886'
    transform = ocio.DisplayViewTransform(src='scene_linear', display=display, view='AgX')
    processor = config.getProcessor(transform).getDefaultCPUProcessor()
    size = args.eye
    packed = np.empty((size, 2 * size, 3), dtype='<u2')
    if args.still:
        for index,eye in enumerate(('L','R')):
            path=args.frames/f'{args.shot}-{args.first:06d}_{eye}.exr'
            packed[:,index*size:(index+1)*size]=read_eye(path,size,processor)
        tmp=args.output.with_suffix('.partial.png')
        image=oiio.ImageOutput.create(str(tmp))
        spec=oiio.ImageSpec(2*size,size,3,oiio.UINT16)
        spec.attribute('oiio:ColorSpace','sRGB')
        if not image or not image.open(str(tmp),spec):
            raise RuntimeError(str(tmp))
        try:
            if not image.write_image(packed):
                raise RuntimeError(image.geterror())
        finally:
            image.close()
        tmp.replace(args.output)
        return
    command = [
        args.ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
        '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-video_size', f'{2 * size}x{size}',
        '-framerate', str(args.fps), '-i', 'pipe:0', '-an',
        '-vf', 'scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=p010le',
        '-c:v', 'hevc_nvenc', '-preset', 'p6', '-tune', 'hq', '-profile:v', 'main10',
        '-tier', 'high', '-level', '6.2', '-rc', 'vbr', '-cq', '17',
        '-b:v', '160M', '-maxrate', '240M', '-bufsize', '320M',
        '-spatial-aq', '1', '-g', str(args.fps), '-bf', '0', '-forced-idr', '1',
        '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709',
        '-color_trc', 'bt709', '-tag:v', 'hvc1', '-video_track_timescale', '90000',
        '-movflags', '+faststart', str(args.output)
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            for frame in range(args.first, args.stop):
                stem = f'{args.shot}-{frame:06d}'
                for index, eye in enumerate(('L', 'R')):
                    path = args.frames / f'{stem}_{eye}.exr'
                    packed[:, index * size:(index + 1) * size] = read_eye(path, size, processor)
                encoder.stdin.write(memoryview(packed).cast('B'))
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError('HEVC encoding failed')
        except BaseException:
            encoder.kill()
            encoder.wait()
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--frames', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ocio', type=Path, required=True)
    parser.add_argument('--ffmpeg', required=True)
    parser.add_argument('--shot', required=True)
    parser.add_argument('--still',action='store_true')
    for option in ('first', 'stop', 'fps', 'eye'):
        parser.add_argument('--' + option, type=int, required=True)
    encode(parser.parse_args())
