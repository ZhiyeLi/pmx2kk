"""Adapt opaque PMX atlases to the target item shader's fixed alpha test.
Only an output copy is changed. Zero-alpha holes remain holes; RGB is untouched.
"""
import numpy as np

def cutout_alpha(pixels,opacity=1.):
    result=np.array(pixels,dtype=np.float32,copy=True)
    if opacity<.999:return result,dict(applied=False,reason='authored translucent material requires review')
    alpha=result[...,3];covered=alpha>0
    changed=covered&(alpha<1)
    alpha[covered]=.5+.5*alpha[covered]
    return result,dict(applied=True,changed_pixels=int(changed.sum()),transparent_pixels=int((~covered).sum()),rule='zero remains zero; positive a becomes 0.5+0.5*a for fixed 0.5 alpha test',rgb_changed=False)

def prepare(image,opacity):
    pixels=np.empty(len(image.pixels),dtype=np.float32);image.pixels.foreach_get(pixels)
    values,evidence=cutout_alpha(pixels.reshape(-1,4),opacity)
    copy=image.copy();copy.pixels.foreach_set(values.ravel());copy.update()
    return copy,evidence
