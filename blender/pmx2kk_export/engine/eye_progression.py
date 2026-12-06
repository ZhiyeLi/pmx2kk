"""Bake visibility-gated iris clearance into native progressive blend shapes."""
import numpy as np


def frames(authored, corrected, weights, names, report, interface):
    result={};rows=report['channels'];maximum=interface['eye_max_open']
    open_indices={op for op,cl in zip(interface['eye_open'],interface['eye_close']) if op!=cl}
    for k,name in enumerate(names):
        correction=corrected[k]-authored[k]
        if not np.any(np.abs(correction)>1e-10):continue
        selected=[r for r in rows if r['channel']==name]
        if not selected:raise ValueError('Eye correction lacks a closure profile: '+name)
        limit=maximum if k in open_indices else 1.
        levels={1.,limit}
        for row in selected:
            start=row['correction_start']
            levels.update(float(t*limit) for t in np.linspace(start,1.,7) if t>0)
        # Unity stores weights as float32. Left/right closure grids can contain
        # the same knot with different float64 rounding (e.g. .975 and
        # .9750000000000001). Merge in the final weight domain, then evaluate
        # both eye profiles at that exact knot instead of dropping one eye.
        unity_levels=np.unique(np.asarray([t*100. for t in levels],dtype='<f4'))
        if not np.isfinite(unity_levels).all() or unity_levels[0]<=0:
            raise ValueError('Invalid progressive eye weights: '+name)
        output=[]
        for weight in unity_levels:
            weight=float(weight);t=weight/100.
            gain=np.zeros(len(weights))
            for row in selected:
                side=0 if row['eye']=='L' else 1
                start=row['correction_start'];u=np.clip((t/limit-start)/max(1.-start,1e-8),0.,1.)
                gate=u*u*(3.-2.*u)
                ids=(weights[:,side]>.01)&(np.argmax(weights,axis=1)==side)
                gain[ids]=t*gate
            delta=authored[k]*t+correction*gain[:,None]
            if t==1.:delta=corrected[k].copy()
            output.append((weight,delta))
        result[name]=output
    return result
