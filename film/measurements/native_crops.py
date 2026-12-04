"""Extract four unresampled RGB regions from each eye of a native inspection PNG."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from production import find_tool

EYE = 4096
TILE = 448
# Coordinates on the rectilinear view used to compare the reference photographs.
# Each row gives the chapter, time interval, lens, viewport, and four features.
VIEWS = (
    ('flyby', 36, 72, 22, (680, 460), (
        ('visor and helmet rim', .625, .472), ('working glove and grip', .623, .630),
        ('manipulator insulation', .204, .882), ('orbital cloud deck', .315, .16))),
    ('elevator', 72, 76, 17.5, (1120, 740), (
        ('outer cables', .18, .50), ('reactor crown', .77, .76),
        ('distant ridge', .54, .43), ('valley cloud', .38, .62))),
    ('elevator', 76, 84, 17.5, (1120, 740), (
        ('open grating', .16, .49), ('wound main cable', .62, .27),
        ('carriage', .40, .68), ('distant rock', .76, .18))),
    ('elevator', 84, 87, 20, (1120, 740), (
        ('trunnion', .36, .51), ('intake', .64, .81),
        ('cloud front', .81, .25), ('manifold', .21, .89))),
    ('elevator', 87, 90, 24, (1120, 740), (
        ('inlet shaft and bell mouth', .34, .75), ('frozen hood lip', .49, .55),
        ('shell journal', .13, .46), ('perforated cheek and service gallery', .83, .77))),
    ('rings', 90, 108, 22, (700, 455), (
        ('sunlit atmospheric bands', .57, .39), ('terminator haze', .75, .38),
        ('ring crossing at the planetary limb', .54, .74), ('radial ring lanes', .46, .83))),
    ('rings', 108, 126, 22, (700, 455), (
        ('resolved foreground ice', .81, .82), ('intermediate ice particles', .43, .66),
        ('ring horizon against Saturn', .57, .38), ('dust and particle shadows', .24, .71))),
)

# Registered in the saved, level VR head frame. Coordinates come from the
# four lines of sight in the supplied shaft photograph, including its roll.
OVERLOOK_VIEW = ('elevator', 80, 84, 36, (1120, 740), (
    ('numbered carriage roof', .51350, .53686),
    ('radial service bridge', .47906, .36567),
    ('lower transfer crown', .46895, .76848),
    ('upper guide and tension lines', .57261, .53819)))


def window_origin(u, v, tan_x, tan_y):
    x, y = (2*u-1)*tan_x, (1-2*v)*tan_y
    lon = math.atan(x)
    lat = math.atan2(y, math.hypot(1, x))
    # A half-equirectangular eye spans exactly pi radians on each axis.
    centre_x = round(EYE*(.5+lon/math.pi))
    centre_y = round(EYE*(.5-lat/math.pi))
    return (min(EYE-TILE, max(0, centre_x-TILE//2)),
            min(EYE-TILE, max(0, centre_y-TILE//2)))


def inspect(source, output, shaft_view='project'):
    match = re.fullmatch(r'([a-z]+)-(\d{6})', source.stem)
    if not match:
        raise ValueError('Use a named original inspection frame, e.g. elevator-007920.png.')
    shot, frame = match[1], int(match[2])
    view = next((entry for entry in VIEWS if entry[0]==shot and entry[1]*90<=frame<entry[2]*90), None)
    if shot=='elevator' and 80*90<=frame<84*90:
        if shaft_view=='project':
            spec=json.loads((Path(__file__).resolve().parents[1]/'timeline.json').read_text('utf8'))
            cuts=next(s['cuts'] for s in spec['shots'] if s['id']=='elevator')
            shaft_view='overlook' if 80 in cuts else 'inner'
        if shaft_view=='overlook':
            view=OVERLOOK_VIEW
    if view is None:
        raise ValueError('Photographic detail windows are defined for the flyby, elevator and rings chapters.')
    original = oiio.ImageBuf(str(source))
    spec = original.spec()
    if (spec.width, spec.height)!=(2*EYE, EYE) or spec.nchannels<3 or spec.format!=oiio.UINT16:
        raise ValueError('Expected an 8192 × 4096, 16-bit stereo inspection PNG.')
    _, _, _, lens, (width, height), regions = view
    tan_x, tan_y = 18/lens, 18/lens*height/width
    hfov, vfov = (math.degrees(2*math.atan(t)) for t in (tan_x, tan_y))
    output.mkdir(parents=True, exist_ok=True)
    ffmpeg = find_tool('ffmpeg')
    coordinates = {}
    for eye, offset in (('left', 0), ('right', EYE)):
        atlas = np.empty((TILE*2, TILE*2, 3), dtype=np.uint16)
        coordinates[eye] = {}
        for i, (name, u, v) in enumerate(regions):
            x, y = window_origin(u, v, tan_x, tan_y)
            x += offset
            raw = original.get_pixels(oiio.UINT16, oiio.ROI(x, x+TILE, y, y+TILE, 0, 1, 0, 3))
            if raw is None or raw.shape!=(TILE, TILE, 3):
                raise OSError(original.geterror() or 'Incomplete native pixel window')
            row, col = divmod(i, 2)
            atlas[row*TILE:(row+1)*TILE, col*TILE:(col+1)*TILE] = raw
            coordinates[eye][name] = {'source_xy': [x, y], 'atlas_xy': [col*TILE, row*TILE]}
        target = output/f'{eye}-native.png'
        writer = oiio.ImageOutput.create(str(target))
        if not writer or not writer.open(str(target), oiio.ImageSpec(2*TILE, 2*TILE, 3, oiio.UINT16)):
            raise OSError(str(target))
        try:
            if not writer.write_image(atlas):
                raise OSError(writer.geterror())
        finally:
            writer.close()
        viewport = (f'crop={EYE}:{EYE}:{offset}:0,v360=input=hequirect:output=flat:'
                    f'w=1400:h={round(1400*height/width)}:h_fov={hfov:.7f}:v_fov={vfov:.7f}:interp=lanczos')
        subprocess.run([str(ffmpeg), '-hide_banner', '-loglevel', 'error', '-xerror', '-y', '-threads', '2',
                        '-i', str(source), '-filter_threads', '2', '-vf', viewport, '-frames:v', '1',
                        '-q:v', '2', str(output/f'{eye}-view.jpg')], check=True)
    with source.open('rb') as stream:
        checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = {'source': source.name, 'sha256': checksum, 'frame': frame, 'fps': 90, 'eye_size_px': EYE,
              'tile_size_px': TILE, 'horizontal_fov_deg': hfov, 'vertical_fov_deg': vfov,
              'regions': coordinates,'shaft_view':shaft_view if shot=='elevator' and 80*90<=frame<84*90 else None}
    (output/'coordinates.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(output, flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--shaft-view', choices=('project','inner','overlook'), default='project',
                        help='Select the camera used at 80–84 s when reading an older project revision.')
    cli = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    source = cli.source.resolve()
    inspect(source, cli.out or source.parent/'crops'/source.stem,cli.shaft_view)
