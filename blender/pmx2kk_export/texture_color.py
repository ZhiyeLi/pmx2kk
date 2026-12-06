"""Bake a linear material multiplier into Blender image pixel storage."""
import numpy as np


def tint_pixels(pixels,color,colorspace='sRGB',is_float=False):
    result=np.array(pixels,dtype=np.float32,copy=True)
    rgb=result[...,:3]
    # Byte-image pixels are exposed encoded, although shader color inputs and
    # texture multiplication operate in scene-linear light. Float image pixels
    # are already linear. Alpha is coverage and must never be gamma converted.
    encoded=colorspace=='sRGB' and not is_float
    if encoded:
        rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    rgb=rgb*np.asarray(color[:3],dtype=np.float32)
    if encoded:
        rgb=np.where(rgb<=.0031308,rgb*12.92,1.055*np.maximum(rgb,0)**(1/2.4)-.055)
    result[...,:3]=rgb
    return result
