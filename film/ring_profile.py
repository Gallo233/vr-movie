"""Extract a radius-calibrated colour and opacity strip from Cassini PIA11142."""
from pathlib import Path
import sys

import numpy as np
import OpenImageIO as oiio


def extract(source, destination):
    image = oiio.ImageBuf(str(source)).get_pixels(oiio.UINT8)
    if image.shape[:2] != (1439, 12126):
        raise ValueError('Expected the full-resolution PIA11142 mosaic')
    # At the ansa the central horizontal scan is radial. A narrow median
    # rejects JPEG/shot noise without softening the thin Keeler and Encke gaps.
    strip = np.median(image[714:724, :, :3], axis=0) / 255.0
    radius = np.linspace(74000, 140750, 12288)
    knots = [74000, 74658, 92000, 117580, 122170, 133590, 136775, 140220, 140750]
    px = np.interp(radius, knots, [1020, 1116, 3595, 8102, 8580, 10583, 11050, 11624, 11700])
    rgb = np.stack([np.interp(px, np.arange(len(strip)), c) for c in strip.T], axis=-1)
    luminance = rgb @ [0.2126, 0.7152, 0.0722]
    # The image measures reflected light. Optical depth is an artistic model
    # constrained by band boundaries, not a stellar-occultation measurement.
    depth = np.interp(radius, [74000, 74658, 91650, 92100, 117490, 117610, 121800, 122200,
                              136730, 136790, 140750],
                      [0, 0.15, 0.29, 1.50, 2.20, 0.21, 0.18, 0.85, 0.74, 0.02, 0.02])
    opacity = 1 - np.exp(-depth * np.clip(luminance * 1.85, 0, 2.2))
    for centre, width in [(133590, 160), (136505, 19)]:
        edge = np.clip((abs(radius-centre)-width)/12, 0, 1)
        opacity *= edge
    f_ring = np.exp(-((radius-140220)/24)**2)
    opacity = np.maximum(opacity, 0.29*f_ring)
    # Separate the particles' albedo from their projected filling factor.
    hue = rgb / np.maximum(luminance[:, None], 0.025)
    albedo = np.clip(hue * (0.47+0.42*luminance[:, None]), 0, 1)
    albedo += (0.74-albedo)*f_ring[:, None]
    rgba = np.column_stack((albedo, opacity))
    pixels = np.tile(np.rint(rgba * 65535).astype(np.uint16), (8, 1, 1))
    out = oiio.ImageOutput.create(str(destination))
    spec = oiio.ImageSpec(len(radius), 8, 4, oiio.UINT16)
    spec.attribute('oiio:UnassociatedAlpha', 1)
    if not out.open(str(destination), spec) or not out.write_image(pixels):
        raise RuntimeError(out.geterror())
    out.close()


if __name__ == '__main__':
    extract(Path(sys.argv[1]), Path(sys.argv[2]))
