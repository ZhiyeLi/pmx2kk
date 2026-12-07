"""Preserve authored coverage; the native bake selects a matching shader."""
import numpy as np

def cutout_alpha(pixels,opacity=1.):
    result=np.array(pixels,dtype=np.float32,copy=True)
    if not np.isfinite(result).all() or not np.isfinite(opacity):
        raise ValueError('材质透明度包含非有限值')
    alpha=result[...,3]
    alpha[:]=np.clip(alpha,0,1)*float(np.clip(opacity,0,1))
    # Classify serialized RGBA8 coverage. Even a small ornament can be translucent.
    encoded=np.rint(alpha*255);partial=(encoded>0)&(encoded<255)
    return result,dict(applied=True,mode='BLEND' if partial.any() else 'CUTOUT',
                       partial_pixels=int(partial.sum()),transparent_pixels=int((encoded==0).sum()),
                       opacity=float(opacity),rule='texture alpha times material opacity; no alpha lift',rgb_changed=False)

def prepare(image,opacity):
    pixels=np.empty(len(image.pixels),dtype=np.float32);image.pixels.foreach_get(pixels)
    values,evidence=cutout_alpha(pixels.reshape(-1,4),opacity)
    copy=image.copy();copy.pixels.foreach_set(values.ravel());copy.update()
    return copy,evidence
